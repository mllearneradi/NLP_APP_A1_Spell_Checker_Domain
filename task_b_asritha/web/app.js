"use strict";
const $ = id => document.getElementById(id);
const el = (tag, text, klass) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (klass) e.className = klass; return e; };
const domainNames = {healthcare:"Healthcare", software:"Software", general:"General", mixed:"Mixed", auto:"Auto"};
let result = null, selected = new Map(), resultsData = null, reportLoaded = false, requestId = 0;
const examples = {healthcare:"The patient has tachycarda and hypoglycema. The ECG results are stable.", software:"The databse returns a JSON payload. Enable asyncronous callbacks."};
function resetOutput() {
  requestId++;
  $("check").disabled=false;
  result = null; selected.clear(); $("output").textContent="Your corrected text will appear here."; $("output").className="output empty";
  $("decisions").textContent="Run the checker to review decisions."; $("decisions").className="empty";
  for (const id of ["resolved","count","protected"]) $(id).textContent="—";
  $("copy").disabled=true; $("status").textContent=""; $("status").className="subtle";
}
function example(domain) { $("source").value=examples[domain]; $("domain").value=domain; resetOutput(); }
$("medical").onclick=()=>example("healthcare");
$("technical").onclick=()=>example("software");
$("clear").onclick=()=>{$("source").value="";resetOutput();$("source").focus();};
for(const id of ["source","domain","strategy","threshold"]) $(id).addEventListener(id==="source"?"input":"change",resetOutput);
function refreshOutput() {
  if(!result)return;
  const chars=Array.from(result.original);
  const edits=result.decisions.filter(d=>selected.has(d.start)&&selected.get(d.start)!==d.original).sort((a,b)=>a.start-b.start);
  let cursor=0;
  const output=$("output"); output.replaceChildren(); output.className="output";
  for(const d of edits) {
    output.append(document.createTextNode(chars.slice(cursor,d.start).join("")));
    output.append(el("mark",selected.get(d.start))); cursor=d.end;
  }
  output.append(document.createTextNode(chars.slice(cursor).join("")));
  $("count").textContent=edits.length; $("copy").disabled=false;
}
function renderResult(r) {
  result=r; selected=new Map(); $("decisions").replaceChildren(); $("decisions").className="";
  $("resolved").textContent=domainNames[r.domain]||r.domain;
  $("protected").textContent=r.decisions.filter(d=>d.action==="protected").length;
  if (!r.decisions.length) $("decisions").append(el("p","No spelling changes detected.","subtle"));
  for(const d of r.decisions) {
    const row=el("div",undefined,"decision"); const info=el("div");
    const heading=el("div",undefined,"decision-title");
    heading.append(el("strong",d.original),el("span",({correct:"Auto correction",suggest:"Review suggestion",protected:"Protected",retain:"Retain"})[d.action]||d.action,"badge"+(d.action==="suggest"?" warn":"")));
    info.append(heading,el("small",d.reason+(typeof d.confidence==="number"?" · confidence "+d.confidence.toFixed(2):""),"subtle"));
    row.append(info);
    if(d.candidates&&d.candidates.length) {
      const choice=el("select",undefined,"decisions-select");
      choice.setAttribute("aria-label","Correction for "+d.original);
      const keep=el("option","Keep: "+d.original); keep.value=d.original; choice.append(keep);
      for(const c of d.candidates) if(c.word!==d.original) {
        const option=el("option",c.word+" — score "+c.ranking_score.toFixed(2)); option.value=c.word; choice.append(option);
      }
      const initial=d.action==="correct"&&d.replacement?d.replacement:d.original; selected.set(d.start,initial); choice.value=initial;
      choice.onchange=()=>{selected.set(d.start,choice.value);refreshOutput();};
      row.append(choice);
    }
    $("decisions").append(row);
  }
  refreshOutput();
}
$("check").onclick=async()=>{
  const text=$("source").value;
  if(!text.trim()){ $("status").textContent="Enter text first.";return; }
  const myId=++requestId; $("check").disabled=true; $("status").className="subtle"; $("status").textContent="Checking…";
  try {
    const response=await fetch("/api/check",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text,domain:$("domain").value,strategy:$("strategy").value,threshold:Number($("threshold").value)})});
    const body=await response.json();
    if(myId!==requestId)return;
    if(!response.ok)throw Error(body.error||"Unable to check text");
    renderResult(body); $("status").textContent="Analysis complete.";
  } catch(e) { if(myId===requestId){$("status").textContent=e.message;$("status").className="error";} }
  finally {if(myId===requestId)$("check").disabled=false;}
};
$("copy").onclick=async()=>{
  try {await navigator.clipboard.writeText($("output").textContent); $("copy").textContent="Copied"; }
  catch { $("copy").textContent="Select text to copy"; }
  setTimeout(()=>$("copy").textContent="Copy",1500);
};
function appendRow(table,values){const row=el("tr");for(const value of values)row.append(el("td",String(value??"—")));table.append(row);}
function fmt(v){return v==null?"—":Number(v).toFixed(2)+"%";}
function paintEvaluation() {
  if(!resultsData)return;
  const domain=$("eval-domain").value, threshold=Number($("eval-threshold").value);
  const scoped=resultsData.metrics.filter(m=>m.domain===domain);
  $("metric-cards").replaceChildren(); $("metrics").replaceChildren(); $("predictions").replaceChildren();
  for(const m of scoped.filter(m=>m.threshold===threshold)) {
    const card=el("div",undefined,"metric");card.append(el("span",m.strategy==="general"?"General spell checker":"Domain-adaptive spell checker","subtle"),el("strong",fmt(m.correction_accuracy_pct)),el("small",m.corrected_error_tokens+" of "+m.error_tokens+" erroneous tokens restored","subtle"));const bar=el("div",undefined,"bar "+m.strategy);const fill=el("div");fill.style.width=m.correction_accuracy_pct+"%";bar.append(fill);card.append(bar);$("metric-cards").append(card);
  }
  for(const m of scoped)appendRow($("metrics"),[m.strategy,m.threshold.toFixed(2),fmt(m.correction_accuracy_pct),fmt(m.false_correction_rate_pct),fmt(m.domain_term_preservation_pct),fmt(m.anchor_proxy_pct),fmt(m.exact_sentence_pct)]);
  const predictions=resultsData.predictions.filter(p=>(domain==="all"||p.domain===domain)&&Number(p.threshold)===threshold&&p.strategy===$("pred-strategy").value&&($("pred-filter").value==="all"||p.exact_sentence!=="1"));
  for(const p of predictions)appendRow($("predictions"),[p.id,p.original,p.expected_spelling,p.generated,p.exact_sentence==="1"?"Match":"Mismatch"]);
  if(!predictions.length)appendRow($("predictions"),["—","No matching rows","","",""]);
}
async function loadData(){
  if(resultsData)return;
  try {const res=await fetch("/api/evaluation");if(!res.ok)throw Error("Could not read evaluation");resultsData=await res.json();for(const d of resultsData.dataset)appendRow($("dataset-rows"),[d.id,domainNames[d.domain]||d.domain,d.category.replaceAll("_"," "),d.original,d.expected_spelling]);paintEvaluation();}
  catch(e){$("metric-cards").textContent=e.message;$("dataset-rows").textContent=e.message;}
}
for(const id of ["eval-domain","eval-threshold","pred-strategy","pred-filter"])$(id).onchange=paintEvaluation;
for(const tab of document.querySelectorAll(".tab"))tab.onclick=async()=>{
  for(const t of document.querySelectorAll(".tab"))t.classList.toggle("active",t===tab);
  for(const p of document.querySelectorAll(".panel"))p.hidden=p.id!==tab.dataset.panel;
  if(["evaluation","dataset"].includes(tab.dataset.panel))await loadData();
  if(tab.dataset.panel==="report"&&!reportLoaded){
    try{const res=await fetch("/download/report.md");if(!res.ok)throw Error("Report unavailable");$("report-body").textContent=await res.text();reportLoaded=true;}catch(e){$("report-body").textContent=e.message;}
  }
};
