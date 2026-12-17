"""Transparent offline domain-aware lexical spell correction.

No grammar modification is performed. Confidence is a heuristic ranking score,
not a calibrated probability. All offsets refer to the original string.
"""
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
import json
import re
import string

DATA = Path(__file__).parent / "data"
TOKEN = re.compile(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*")
ALPHABET = string.ascii_lowercase
COMMON = set("""the a an is are was were be been being to of in on with for from by at and or not
it its this that these those as has have had can could will would should may might must
patient patients doctor nurse report reports test tests result results blood pressure
system service application request response server client data error errors code file
files stored storage running run check checked update updated status stable normal
good new old first second next before after during treatment received record records
note notes review reviewed follow up use used needs need using change changes no
clear clean cleanly correct correction corrects general local remote open closed
diagnosis spelling program access process sample document documentation heart follow
health level levels time times value values day days high low left right higher lower
failed failure success successful successfully please restart restarted start started
stop stopped send sent added add remove removed configuration configure connected
connection query queries read write written words word sentence sentences assess
admit admitted show shows showed monitor monitored present absent fever pain
oxygen medicine dose doses normal urgent early later large small active inactive
returned returns return user users team member members enable enabled disable disabled
log logs logging function functions class classes object objects release released
contact plan plans place place order ordered repeat repeated measured measure
attach attached action actions detail details line lines message messages feature
features saved save result results state states set settings options option""".split())

@dataclass(frozen=True)
class Candidate:
    word: str
    distance: int
    ranking_score: float
    domain_term: bool
    context_hits: int

def osa(a, b):
    """Optimal string alignment distance (adjacent transposition costs one)."""
    d = [[0]*(len(b)+1) for _ in range(len(a)+1)]
    for i in range(len(a)+1): d[i][0] = i
    for j in range(len(b)+1): d[0][j] = j
    for i in range(1,len(a)+1):
        for j in range(1,len(b)+1):
            d[i][j] = min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1]+(a[i-1]!=b[j-1]))
            if i>1 and j>1 and a[i-1]==b[j-2] and a[i-2]==b[j-1]:
                d[i][j] = min(d[i][j], d[i-2][j-2]+1)
    return d[-1][-1]

@lru_cache(maxsize=5000)
def edits1(w):
    splits = [(w[:i], w[i:]) for i in range(len(w)+1)]
    return frozenset(
        [a+b[1:] for a,b in splits if b] +
        [a+b[1]+b[0]+b[2:] for a,b in splits if len(b)>1] +
        [a+c+b[1:] for a,b in splits if b for c in ALPHABET] +
        [a+c+b for a,b in splits for c in ALPHABET]
    ) - {w}

def surface(word, original, domain_case):
    if word in domain_case and domain_case[word].lower()!=domain_case[word]:
        return domain_case[word]
    return word.upper() if original.isupper() else word.capitalize() if original.istitle() else word

class DomainSpellChecker:
    def __init__(self, general_words=None):
        # Optional iterable lets Task A supply its own dictionary vocabulary.
        if general_words is None:
            general_words = (DATA / "general_words.txt").read_text(encoding="utf-8").splitlines()
        self.general = {w.lower() for w in general_words} | COMMON
        raw = json.loads((DATA / "domains.json").read_text(encoding="utf-8"))
        self.groups = {d:{name:{w.lower() for w in words} for name,words in groups.items()} for d,groups in raw.items()}
        self.cases = {d:{w.lower():w for terms in groups.values() for w in terms} for d,groups in raw.items()}
        self.vocab = {d:set(case) for d,case in self.cases.items()}
        self.all_domain = set().union(*self.vocab.values())

    def identify_domain(self, text):
        words = {m.group().lower() for m in TOKEN.finditer(text)}
        scores = {d:len(words & (v-set().union(*(vs for od,vs in self.vocab.items() if od!=d)))) for d,v in self.vocab.items()}
        ranked = sorted(scores, key=lambda d:(-scores[d],d))
        if scores[ranked[0]]==0: label="general"
        elif scores[ranked[1]]>0: label="mixed"
        else: label=ranked[0]
        return label, scores

    def analyze(self, text, domain="auto", strategy="adaptive", threshold=0.70):
        """Return a JSON-serializable spelling-only result, with alternatives and offsets."""
        if strategy not in {"general","adaptive"}: raise ValueError("strategy must be general or adaptive")
        if domain not in {"auto","healthcare","software","mixed","general"}: raise ValueError("invalid domain")
        if not 0 <= threshold <= 1: raise ValueError("threshold must be in [0,1]")
        inferred, evidence = self.identify_domain(text)
        resolved = inferred if domain=="auto" else domain
        used = (list(self.vocab) if resolved=="mixed" else [resolved] if resolved in self.vocab else []) if strategy=="adaptive" else []
        dc = {k:v for d in used for k,v in self.cases[d].items()}
        domain_terms=set(dc)
        known = self.general | domain_terms
        matches=list(TOKEN.finditer(text))
        tokens=[m.group().lower() for m in matches]
        changes=[]; decisions=[]; out=[]; cursor=0
        for i,m in enumerate(matches):
            original=m.group(); w=original.lower()
            # Preserve digits, compounds, short acronyms, mixed-case code/identifiers.
            # The same shared guard is applied to BOTH strategies.
            if w in domain_terms:
                decisions.append({"original":original,"start":m.start(),"end":m.end(),"action":"protected","reason":"domain vocabulary","candidates":[]})
                continue
            if not w.isalpha() or len(w)<3 or len(w)>40 or (original.isupper() and len(w)<=4) or (not original.islower() and not original.istitle() and not original.isupper()):
                continue
            if w in self.general:
                continue
            if original.istitle() and i>0 and not re.search(r"[.!?]\s*$",text[matches[i-1].end():m.start()]):
                # Conservatively retain likely names; domain candidates can still be proposed below.
                if not used: continue
                likely_name=True
            else:
                likely_name=False
            options = edits1(w) & known
            # Candidate pool has a bounded two-edit search over domain terms only.
            if used:
                options |= {t for t in domain_terms if t.isalpha() and abs(len(t)-len(w))<=2 and t[0]==w[0] and osa(w,t)<=2}
            neighbors=set(tokens[max(0,i-5):i]+tokens[i+1:i+6])
            ranked=[]
            for c in options:
                dist=osa(w,c)
                hits=max((len(neighbors & group) for d in used for group in self.groups[d].values() if c in group),default=0)
                # Normalized, deterministic heuristic; favor local domain context.
                score=(0.81 if dist==1 else 0.65) + (0.10 if c in domain_terms else 0) + min(0.06,0.03*hits) + (0.04 if c in COMMON else 0)
                if len(w)<=3: score-=0.09
                ranked.append(Candidate(c,dist,round(min(1,score),4),c in domain_terms,hits))
            ranked.sort(key=lambda c:(-c.ranking_score,c.distance,c.word))
            # Reduce auto-apply confidence when the best candidates are close.
            confidence=0.0
            if ranked:
                margin=ranked[0].ranking_score-(ranked[1].ranking_score if len(ranked)>1 else 0)
                confidence=round(max(0,ranked[0].ranking_score-(0.12 if margin<0.05 else 0.04 if margin<0.10 else 0)),4)
            candidates=[{**asdict(c),"word":surface(c.word,original,dc)} for c in ranked[:5]]
            best=candidates[0]["word"] if candidates else original
            safe_name=not likely_name or (ranked and ranked[0].domain_term)
            action="correct" if ranked and confidence>=threshold and safe_name else "suggest" if ranked else "retain"
            reason="candidate score meets threshold" if action=="correct" else "possible proper name" if not safe_name else "low confidence" if ranked else "no candidate"
            decision={"original":original,"start":m.start(),"end":m.end(),"action":action,"reason":reason,"confidence":confidence,"candidates":candidates}
            if action=="correct" and best!=original:
                decision["replacement"]=best
                out.extend([text[cursor:m.start()],best]); cursor=m.end()
                changes.append(decision)
            decisions.append(decision)
        out.append(text[cursor:])
        return {"original":text,"corrected":"".join(out),"domain":resolved,"domain_evidence":evidence,
                "strategy":strategy,"threshold":threshold,"changes":changes,"decisions":decisions}

@lru_cache(maxsize=1)
def _default():
    return DomainSpellChecker()

def correct_text(text, domain="auto", strategy="adaptive", threshold=0.70):
    return _default().analyze(text,domain,strategy,threshold)
