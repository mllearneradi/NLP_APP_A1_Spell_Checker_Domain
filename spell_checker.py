#!wget https://norvig.com/big.txt
import urllib.request
import os
import re
import string
from collections import Counter
from typing import List, Set, Tuple, Dict
import difflib
import torch
from transformers import BertTokenizer, BertForMaskedLM

url = "https://norvig.com/big.txt"
filename = "big.txt"

# The Spellchecker class which loads disctionary, 
# Calculates edit distance 1 and 2, calculates lexicon score, context score and combined score.
class SpellChecker:
    def __init__(self, dictionary_file: str = None):
        """
        Initialize the spell checker with a dictionary.

        Args:
            dictionary_file: Path to a text file containing valid words (one per line)
        """
        self.dictionary = set()
        self.word_frequency = Counter()
        self.bigram_frequency = Counter()
        self.total_words = 0

        # Loading Bert Based Model for detecting contextual or real word errors
        model_name = "bert-base-uncased"
        self.tokenizer = BertTokenizer.from_pretrained(model_name)
        self.model = BertForMaskedLM.from_pretrained(model_name)
        self.model.eval()  # Disable dropout for deterministic inference

        # If dictionary file exists then load from that or else use deault dictionary.
        if dictionary_file:
            self.load_dictionary(dictionary_file)
            print(f'File Loaded {dictionary_file}')
        else:
            # Default small dictionary for demonstration
            self.load_default_dictionary()
    
    # Method to load dictionary
    # Load dictionary from a file.
    def load_dictionary(self, file_path: str):
        try:
            #Opens the file, reads lines, lowercases them, strips whitespace,
            with open(file_path, 'r', encoding='utf-8') as f:
                words = [line.strip().lower() for line in f if line.strip()]
                #Adds all words into a set.
                self.dictionary = set(words)
                # Simple frequency model (all words have equal weight)
                self.word_frequency = Counter({word: 1 for word in words})
                self.total_words = sum(self.word_frequency.values())
                self.bigram_frequency = Counter(zip(words, words[1:]))
        except FileNotFoundError:
            print(f"Dictionary file {file_path} not found. Using default dictionary.")
            self.load_default_dictionary()
    # Load a basic dictionary for demonstration.Just hardcodes 117 English words for testing.
    def load_default_dictionary(self):
        words = [
            'hello', 'world', 'python', 'programming', 'computer', 'science',
            'algorithm', 'data', 'structure', 'function', 'variable', 'loop',
            'condition', 'class', 'object', 'method', 'string', 'integer',
            'float', 'boolean', 'list', 'dictionary', 'tuple', 'set',
            'import', 'from', 'def', 'return', 'print', 'input', 'output',
            'file', 'read', 'write', 'open', 'close', 'error', 'exception',
            'try', 'except', 'finally', 'with', 'as', 'if', 'else', 'elif',
            'for', 'while', 'break', 'continue', 'pass', 'lambda', 'yield',
            'the', 'and', 'or', 'not', 'in', 'is', 'this', 'that', 'these',
            'those', 'a', 'an', 'to', 'of', 'for', 'with', 'by', 'from',
            'about', 'into', 'through', 'during', 'before', 'after', 'above',
            'below', 'up', 'down', 'out', 'off', 'over', 'under', 'again',
            'further', 'then', 'once', 'here', 'there', 'when', 'where',
            'why', 'how', 'all', 'any', 'both', 'each', 'few', 'more',
            'most', 'other', 'some', 'such', 'only', 'own', 'same', 'so',
            'than', 'too', 'very', 'can', 'will', 'just', 'should', 'now'
        ]
        self.dictionary = set(words)
        self.word_frequency = Counter({word: 1 for word in words})
    
    # Check if word exists in the dictionary.
    def is_valid_word(self, word: str) -> bool:
        return word.lower() in self.dictionary
    
    # Extract words from text, removing punctuation.
    def extract_words(self, text: str) -> List[str]:
        # Remove punctuation and split into words
        words = re.findall(r'\b[a-zA-Z]+\b', text.lower())
        return words

    # Calculate all candidates to a word with edit distance 1.
    def edit_distance_1(self, word: str) -> Set[str]:
        letters = string.ascii_lowercase
        # splits(apple) generates: [('', 'apple'),('a', 'pple'),('ap', 'ple'),('app', 'le'),('appl', 'e'),('apple', '')]
        splits = [(word[:i], word[i:]) for i in range(len(word) + 1)]
        #For each (L, R) in splits where R is not empty:('', 'apple') → 'pple', ('a', 'pple') → 'aple', ('ap', 'ple') → 'aple', ('app', 'le') → 'appe', ('appl', 'e') → 'appl', ('apple', '') → 'apple'
        # Deletions
        deletes = [L + R[1:] for L, R in splits if R]
        #swap the positions of the first two characters in the original word word for each tuple (L, R) where len(R) > 1.
        # Transpositions
        transposes = [L + R[1] + R[0] + R[2:] for L, R in splits if len(R) > 1]

        # Replacements
        replaces = [L + c + R[1:] for L, R in splits if R for c in letters]

        # Insertions
        inserts = [L + c + R for L, R in splits for c in letters]

        return set(deletes + transposes + replaces + inserts)

    # Calculate all possible words for a given word with edit distance 2.
    def edit_distance_2(self, word: str) -> Set[str]:
        #Take every word e1 that’s one edit away from word and call edit_distance_1(e1) again to find all words one more edit away from e1.
        return set(e2 for e1 in self.edit_distance_1(word)
                  for e2 in self.edit_distance_1(e1))

    # Find all candidates to real word error.
    def get_real_word_error_candidates(self, words: List[str] = [], min_ratio: float = 10.0, max_orig_prob: float = 0.05 ):
    
            detected_errors = []
            
            for idx, word in enumerate(words):
                # Skip non-words (handled by standard non-word spellcheck) or tiny words
                if word not in self.dictionary or len(word) <= 2:
                    continue

                # Real word Candidates with edit distance 1.
                candidates = sorted(c for c in self.edit_distance_1(word) if self.is_valid_word(c))
                if not candidates:
                    continue
    
                # Score original word + all candidates in one BERT forward pass
                all_options = [word] + list(candidates)
                scores = self.get_bert_context_probs(words, target_index=idx, candidates=all_options)   

                # Get the original word Score first.
                orig_score = scores.get(word, 0.0)
                ranked = sorted(candidates, key=lambda c:scores.get(c, 0.0), reverse=True)
                if not ranked:
                    continue
                
                # Find the highest-scoring replacement candidate
                best_cand = max(candidates, key=lambda c: scores.get(c, 0.0))
                best_cand_score = scores.get(best_cand, 0.0)
    
                # Check threshold rules to avoid false positives
                # Add tiny epsilon (1e-9) to avoid division by zero
                ratio = best_cand_score / (orig_score + 1e-9)

                # Checking if original score is less then use best candidate as suggestion and add top 4 candidates
                if orig_score < max_orig_prob and ratio >= min_ratio:
                    detected_errors.append({
                        "index": idx,
                        "error_word": word,
                        "original_score": round(orig_score, 6),
                        "suggestion": best_cand,
                        "suggestion_score": round(best_cand_score, 6),
                        "confidence_ratio": round(ratio, 1),
                        "candidates": [{
                            "word":c, "combined_score": round(scores.get(c,0.0) / (orig_score+1e-9), 4),
                            "spelling_score":0.0, "context_score": round(scores.get(c, 0.0),8)
                        } for c in ranked[:4]
                        ]
                    })
    
            return detected_errors     
    
    # Find all candidate for non-word error.
    def get_non_word_candidates(self, word: str, prev_word: str = None, next_word: str = None, max_distance: int = 2) -> List[Tuple[str, float, float, float]]:

        candidates = []
        # If the input word is already in the dictionary there’s no correction needed it’s 100% correct.
        if self.is_valid_word(word):
            return [(word,1.0, 1.0, 1.0)]
            

        # Try edit distance 1 first, filter them to only keep those that exist in the dictionary.
        edit1_candidates = self.edit_distance_1(word)
        valid_edit1 = [w for w in edit1_candidates if self.is_valid_word(w)]

        # If candidates present with edit distance 1 then calculate Lexicon score and context score using bigram and combined score.
        if valid_edit1:
            # for each valid candidate Score based on frequency and similarity
            for candidate in valid_edit1:
                score = self.calculate_score(word, candidate, edit_distance=1)
                ctx_score = self.calc_bigram_context_score(prev_word, candidate, next_word)
                #com_score = score * (ctx_score * 1e6)
                com_score = score * ctx_score
                candidates.append((candidate,com_score, score, ctx_score))

        # If no edit distance 1 candidates and max_distance >= 2, try edit distance 2
        if not candidates and max_distance >= 2:
            edit2_candidates = self.edit_distance_2(word)
            valid_edit2 = [w for w in edit2_candidates if self.is_valid_word(w)]

            for candidate in valid_edit2:
                score = self.calculate_score(word, candidate, edit_distance=2)
                ctx_score = self.calc_bigram_context_score(prev_word, candidate, next_word)
                #com_score = score * (ctx_score * 1e6)
                com_score = score * ctx_score
                candidates.append((candidate,com_score, score, ctx_score))

        # Remove duplicates and sort by score
        unique_candidates = {}
        for candidate, com_score, score, ctx_score in candidates:
            #Checks if this is the first time this candidate has been seen, compare the current score with the existing score for that candidate. If the current score is higher, it means we've found a better match.
            if candidate not in unique_candidates or com_score > unique_candidates[candidate][0]:
                unique_candidates[candidate] = (com_score, score, ctx_score)

        # Convert dictionary back to list of tuples and sort by combined score
        unique_candidates = [
            (candidate, com_score, score, ctx_score)
            for candidate, (com_score, score, ctx_score) in unique_candidates.items()
        ]

        # Sort descending by combined score
        unique_candidates.sort(key=lambda x: x[1], reverse=True)
        return unique_candidates

    # Calculate score using frequence, length difference, overlap.
    def calculate_score(self, original: str, candidate: str, edit_distance: int) -> float:
        #ex ("applr", "apple", 1)→ 0.83
        if edit_distance == 0:
            return 1.0
        
        # Calculate confidence score for a candidate.
        # Base score inversely related to edit distance,If the edit distance is small, the base score is high.
        base_score = 1.0 / (edit_distance + 1)

        # Frequency bonus, If a candidate appears frequently in dictionary, it gets an extra boost if it’s not found, assume frequency 1
        freq_score = self.word_frequency.get(candidate, 1) / 100.0

        # Length similarity bonus, Words with similar lengths are preferred. If difference = 0 → full score (1.0) if lengths differ by 2 → lower score (1 / (2 + 1) = 0.33)
        len_diff = abs(len(original) - len(candidate))
        len_score = 1.0 / (len_diff + 1)

        # Character overlap bonus,Converts both words to sets of unique characters finds overlap.
        overlap = len(set(original) & set(candidate))
        overlap_score = overlap / max(len(set(original)), len(set(candidate)))
        # Each part contributes differently to the final score, base score is main indicator
        return base_score * 0.5 + freq_score * 0.2 + len_score * 0.2 + overlap_score * 0.1

    # Calculate the bert score i.e. context score for proposed model.
    def get_bert_context_probs(self, tokens: List[str], target_index: int, candidates: List[str]) -> Dict[str, float]:
        
        #Masks the word at target_index and asks BERT for the contextual probability
        #of every candidate word in that exact sentence position.
        masked_tokens = tokens.copy()
        masked_tokens[target_index] = self.tokenizer.mask_token
        masked_sentence = " ".join(masked_tokens)

        inputs = self.tokenizer(masked_sentence, return_tensors="pt")
        mask_pos = torch.where(inputs["input_ids"] == self.tokenizer.mask_token_id)[1]

        with torch.no_grad():
            logits = self.model(**inputs).logits

        mask_logits = logits[0, mask_pos, :]
        probs = torch.softmax(mask_logits, dim=-1)[0]

        candidate_probs = {}
        for cand in candidates:
            token_id = self.tokenizer.convert_tokens_to_ids(cand.lower())
            if token_id == self.tokenizer.unk_token_id:
                candidate_probs[cand] = 1e-9  # Very small fallback for rare words
            else:
                candidate_probs[cand] = probs[token_id].item()

        return candidate_probs

    # Calculate score i.e. context score based on bigram model for baseline model.
    def calc_bigram_context_score(self, prev_word, candidate, next_word):

        vocabulary = len(self.dictionary) or 1
        score = 1.0

        if prev_word:
            prob_prev = ( self.bigram_frequency[(prev_word, candidate)] + 1 ) / (self.word_frequency[prev_word] + vocabulary)
            score = score * prob_prev

        if next_word:
            prob_next = (self.bigram_frequency[(candidate, next_word)] + 1) / (self.word_frequency[candidate] + vocabulary)
            score = score * prob_next

        return score

def main():

    if not os.path.exists(filename):
        urllib.request.urlretrieve(url, filename)
    spell_checker = SpellChecker(dictionary_file='big.txt')

    test_sentences = [
    "Helo wrold! This is a smple text with som misspeled words for testng.",
    "I received an email form my manager yesterday.",       # form -> from
    "Please take a seat over their by the window.",        # their -> there
    "The dessert was so dry that no one could walk across it.", # dessert -> desert
    "She went to the store to buy some fresh bread."       # Correct sentence
    "They went too the store to bye some cake.",
    "I want a peace of cake.",
    "Please fill out the from and send it back.",
    "The weather is nice today."
    ]

    # Check for misspellings
    for text in test_sentences:
        print(text)
        #misspellings = spell_checker.check_text(text)
        words = spell_checker.extract_words(text)
        detected = spell_checker.get_real_word_error_candidates(words=words, min_ratio=10.0, max_orig_prob=0.05)
        print("===============")
        print( detected )

#main()