
import re
import sys
import json
import argparse

try:
    from spellchecker import SpellChecker
    SPELL_AVAILABLE = True
except ImportError:
    SPELL_AVAILABLE = False

# ─────────────────────────────────────────────
# MODULE 1: check_spelling()
# ─────────────────────────────────────────────

def check_spelling(text: str) -> list[dict]:
    issues = []

    if SPELL_AVAILABLE:
        spell = SpellChecker()
        # Tokenize: extract words (lowercase, no punctuation)
        words = re.findall(r"\b[a-zA-Z']+\b", text)

        # find_unknown returns words not in the spell dictionary
        misspelled = spell.unknown(words)

        for word in misspelled:
            # Skip very short words and proper-noun candidates
            if len(word) < 3:
                continue
            candidate = spell.correction(word)
            if candidate and candidate != word:
                # Find position of the word in original text (case-insensitive)
                match = re.search(r"\b" + re.escape(word) + r"\b", text, re.IGNORECASE)
                pos = match.start() if match else -1
                issues.append({
                    "type": "spelling",
                    "original": word,
                    "suggestion": candidate,
                    "position": pos,
                    "explanation": f"'{word}' appears to be misspelled. Suggested correction: '{candidate}'."
                })
    else:
        # Built-in fallback: a curated list of common misspellings
        COMMON_MISSPELLINGS = {
            "recieve": "receive",
            "teh": "the",
            "occurence": "occurrence",
            "occured": "occurred",
            "untill": "until",
            "seperate": "separate",
            "definately": "definitely",
            "accomodate": "accommodate",
            "occassion": "occasion",
            "wich": "which",
            "thier": "their",
            "beleive": "believe",
            "goverment": "government",
            "enviroment": "environment",
            "begining": "beginning",
            "calender": "calendar",
            "libary": "library",
            "privelege": "privilege",
            "reccomend": "recommend",
            "relevent": "relevant",
            "wierd": "weird",
            "writting": "writing",
            "wont": "won't",  # common contraction error
        }
        words = re.findall(r"\b[a-zA-Z']+\b", text)
        for word in words:
            lower = word.lower()
            if lower in COMMON_MISSPELLINGS:
                match = re.search(r"\b" + re.escape(word) + r"\b", text, re.IGNORECASE)
                pos = match.start() if match else -1
                issues.append({
                    "type": "spelling",
                    "original": word,
                    "suggestion": COMMON_MISSPELLINGS[lower],
                    "position": pos,
                    "explanation": f"'{word}' is a common misspelling. Suggested: '{COMMON_MISSPELLINGS[lower]}'."
                })

    return issues


# ─────────────────────────────────────────────
# MODULE 2: check_grammar()
# ─────────────────────────────────────────────
SV_AGREEMENT_RULES = [
    # (pattern, bad_match, correction, explanation)
    (r"\b(he|she|it)\s+(go|come|do|have|run|make|want|need|know|think|see|get|give|take)\b",
     None, None,
     "Third-person singular subject requires verb with -s ending (e.g., 'goes', 'comes')."),
    (r"\b(I|we|they|you)\s+(is|was)\b",
     None, None,
     "Incorrect verb form. 'I/We/They/You' should use 'am/are/were', not 'is/was'."),
    (r"\b(he|she|it)\s+(are|were)\b",
     None, None,
     "Third-person singular subject requires 'is/was', not 'are/were'."),
    (r"\b(they|we)\s+was\b",
     None, None,
     "'They/We' should use 'were', not 'was'."),
    (r"\bI\s+are\b",
     None, None,
     "'I' should use 'am', not 'are'."),
]

VERB_CORRECTIONS = {
    "go": "goes", "come": "comes", "do": "does", "have": "has",
    "run": "runs", "make": "makes", "want": "wants", "need": "needs",
    "know": "knows", "think": "thinks", "see": "sees", "get": "gets",
    "give": "gives", "take": "takes",
    "are": "is", "were": "was",
    "was": "were",
}

SUBJ_VERB_MAP = {
    # subject → correct_aux
    "I": {"is": "am", "are": "am", "was": "was", "were": "was"},
    "we": {"is": "are", "was": "were"},
    "they": {"is": "are", "was": "were"},
    "you": {"is": "are", "was": "were"},
    "he": {"are": "is", "were": "was"},
    "she": {"are": "is", "were": "was"},
    "it": {"are": "is", "were": "was"},
}


def check_grammar(text: str) -> list[dict]:
    issues = []
    lower_text = text.lower()

    # ── 2a. Subject-Verb Agreement ──────────────────────────────────────
    # Pattern: third-person singular subject + base verb (missing -s)
    sv_pattern = re.compile(
        r"\b(he|she|it)\s+(go|come|do|have|run|make|want|need|know|think|see|get|give|take)\b",
        re.IGNORECASE
    )
    for m in sv_pattern.finditer(text):
        subj = m.group(1)
        verb = m.group(2).lower()
        corrected_verb = VERB_CORRECTIONS.get(verb, verb + "s")
        issues.append({
            "type": "subject_verb_agreement",
            "original": m.group(0),
            "suggestion": f"{subj} {corrected_verb}",
            "position": m.start(),
            "explanation": (
                f"'{subj}' is third-person singular and requires '{corrected_verb}', not '{verb}'."
            )
        })

    # Pattern: wrong auxiliary (I/we/they/you + is/was; he/she/it + are/were)
    aux_pattern = re.compile(
        r"\b(I|we|they|you|he|she|it)\s+(is|are|was|were)\b",
        re.IGNORECASE
    )
    for m in aux_pattern.finditer(text):
        subj = m.group(1).lower()
        verb = m.group(2).lower()
        fix_map = SUBJ_VERB_MAP.get(subj, {})
        if verb in fix_map:
            corrected = fix_map[verb]
            issues.append({
                "type": "subject_verb_agreement",
                "original": m.group(0),
                "suggestion": f"{m.group(1)} {corrected}",
                "position": m.start(),
                "explanation": (
                    f"'{m.group(1)}' should use '{corrected}', not '{m.group(2)}'."
                )
            })

    # ── 2b. Repeated Words ───────────────────────────────────────────────
    # Match two identical words in a row (e.g., "the the", "is is")
    repeat_pattern = re.compile(r"\b(\w+)\s+\1\b", re.IGNORECASE)
    for m in repeat_pattern.finditer(text):
        issues.append({
            "type": "repeated_word",
            "original": m.group(0),
            "suggestion": m.group(1),
            "position": m.start(),
            "explanation": f"The word '{m.group(1)}' is repeated consecutively. Remove the duplicate."
        })

    # ── 2c. Capitalization Issues ────────────────────────────────────────
    # 1. First word of sentence should be capitalized
    sentences = re.split(r'(?<=[.!?])\s+', text)
    cursor = 0
    for sent in sentences:
        sent = sent.strip()
        if sent:
            first_word_match = re.match(r"([a-zA-Z])", sent)
            if first_word_match:
                first_char = first_word_match.group(1)
                # Find position in original text
                pos_in_text = text.find(sent, cursor)
                if first_char.islower():
                    issues.append({
                        "type": "capitalization",
                        "original": first_char,
                        "suggestion": first_char.upper(),
                        "position": pos_in_text,
                        "explanation": f"Sentence beginning should be capitalized: '{sent[:20]}...'"
                    })
            cursor = text.find(sent, cursor) + len(sent)

    # 2. Standalone pronoun "i" should be "I"
    i_pattern = re.compile(r"\bi\b")
    for m in i_pattern.finditer(text):
        issues.append({
            "type": "capitalization",
            "original": "i",
            "suggestion": "I",
            "position": m.start(),
            "explanation": "The pronoun 'I' must always be capitalized."
        })

    # ── 2d. Basic Punctuation ────────────────────────────────────────────
    # Double spaces
    if re.search(r"  +", text):
        issues.append({
            "type": "punctuation",
            "original": "  (double space)",
            "suggestion": " (single space)",
            "position": text.index("  "),
            "explanation": "Multiple consecutive spaces detected. Use a single space between words."
        })

    # Comma before 'and'/'but' in compound sentences (simple heuristic)
    compound_pattern = re.compile(r"[a-z]\s+(and|but|or)\s+[a-z]", re.IGNORECASE)
    # (We don't flag this as mandatory, just check for missing Oxford comma in lists)

    # Space before punctuation (e.g., "word ," or "word .")
    space_before_punct = re.compile(r"\w\s+[,\.!?;:]")
    for m in space_before_punct.finditer(text):
        issues.append({
            "type": "punctuation",
            "original": m.group(0),
            "suggestion": m.group(0).replace(" ", ""),
            "position": m.start(),
            "explanation": f"There should be no space before punctuation: '{m.group(0).strip()}'."
        })

    # Missing space after punctuation
    missing_space = re.compile(r"[,\.!?;:][a-zA-Z]")
    for m in missing_space.finditer(text):
        # Avoid flagging decimals like 3.14 or ellipsis
        char_before = m.group(0)[0]
        char_after = m.group(0)[1]
        if char_before == "." and char_after.isdigit():
            continue
        issues.append({
            "type": "punctuation",
            "original": m.group(0),
            "suggestion": m.group(0)[0] + " " + m.group(0)[1],
            "position": m.start(),
            "explanation": f"Missing space after punctuation at position {m.start()}."
        })

    return issues


# ─────────────────────────────────────────────
# MODULE 3: apply_corrections()
# ─────────────────────────────────────────────

def apply_corrections(text: str, issues: list[dict]) -> str:
    if not issues:
        return text

    # Sort by position descending so replacements don't shift indices
    sortable = [i for i in issues if i.get("position", -1) >= 0]
    sortable.sort(key=lambda x: x["position"], reverse=True)

    corrected = text

    for issue in sortable:
        original = issue["original"]
        suggestion = issue["suggestion"]
        pos = issue["position"]

        if pos < 0 or not original or not suggestion:
            continue

        # Slice-based replacement at exact position
        end_pos = pos + len(original)
        if end_pos <= len(corrected) and corrected[pos:end_pos] == original:
            corrected = corrected[:pos] + suggestion + corrected[end_pos:]
        else:
            # Fallback: first-occurrence replacement if position drifted
            corrected = corrected.replace(original, suggestion, 1)

    # Clean up double spaces introduced by word removal
    corrected = re.sub(r"  +", " ", corrected).strip()

    return corrected


# ─────────────────────────────────────────────
# MODULE 4: generate_report()
# ─────────────────────────────────────────────

def generate_report(original_text: str, issues: list[dict], corrected_text: str) -> dict:
    """
    Assembles a structured JSON-compatible report with:
      - Summary statistics
      - Grouped issues by type
      - Corrected text
      - Original text
    """
    # Group issues by type
    grouped = {}
    for issue in issues:
        t = issue["type"]
        grouped.setdefault(t, []).append(issue)

    report = {
        "original_text": original_text,
        "corrected_text": corrected_text,
        "summary": {
            "total_issues": len(issues),
            "spelling_errors": len(grouped.get("spelling", [])),
            "grammar_errors": len(grouped.get("subject_verb_agreement", [])),
            "repeated_words": len(grouped.get("repeated_word", [])),
            "capitalization_issues": len(grouped.get("capitalization", [])),
            "punctuation_issues": len(grouped.get("punctuation", [])),
        },
        "issues": grouped,
    }

    return report


# ─────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────

def analyze_text(text: str, verbose: bool = True) -> dict:
    if not text or not text.strip():
        return {"error": "Input text is empty."}

    # Stage 1: Collect all issues
    spelling_issues = check_spelling(text)
    grammar_issues = check_grammar(text)
    all_issues = spelling_issues + grammar_issues

    # Stage 2: Apply corrections
    corrected = apply_corrections(text, all_issues)

    # Stage 3: Generate structured report
    report = generate_report(text, all_issues, corrected)

    if verbose:
        print_report(report)

    return report


def print_report(report: dict):
    s = report["summary"]
    print("\n" + "═" * 55)
    print("  GRAMMAR & SPELLING FEEDBACK TOOL — REPORT")
    print("═" * 55)

    print(f"\n ORIGINAL TEXT:\n  {report['original_text']}")
    print(f"\n CORRECTED TEXT:\n  {report['corrected_text']}")

    print(f"\n SUMMARY ({s['total_issues']} issue(s) found):")
    print(f"  • Spelling errors       : {s['spelling_errors']}")
    print(f"  • Grammar errors        : {s['grammar_errors']}")
    print(f"  • Repeated words        : {s['repeated_words']}")
    print(f"  • Capitalization issues : {s['capitalization_issues']}")
    print(f"  • Punctuation issues    : {s['punctuation_issues']}")

    if report["issues"]:
        print("\n DETAILED ISSUES:")
        for issue_type, items in report["issues"].items():
            label = issue_type.replace("_", " ").upper()
            print(f"\n  [{label}]")
            for item in items:
                print(f"    Original   : '{item['original']}'")
                print(f"    Suggestion : '{item['suggestion']}'")
                print(f"    Reason     : {item['explanation']}")
                print()
    else:
        print("\n✓ No issues found. Text looks great!")

    print("═" * 55 + "\n")


# ─────────────────────────────────────────────
# DEMO EXAMPLES
# ─────────────────────────────────────────────

DEMO_INPUTS = [
    "she go to the the store evry day and i am happy.",
    "He recieve the package yesterday.It was late.",
    "They was running fast. the cat have a long tail.",
    "I beleive we should  seperate the tasks untill monday.",
    "The goverment annouced new enviroment policies.",
]


def run_demo():
    print("\n" + "★" * 55)
    print("  DEMO MODE — Running 5 example inputs")
    print("★" * 55)
    for i, sample in enumerate(DEMO_INPUTS, 1):
        print(f"\n──── EXAMPLE {i} ────")
        analyze_text(sample, verbose=True)


# ─────────────────────────────────────────────
# CLI ENTRY POINT
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Grammar & Spelling Feedback Tool",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog="""
Examples:
  python grammar_tool.py "she go to the store."
  python grammar_tool.py "He recieve the package.It was late."
  python grammar_tool.py --demo
  python grammar_tool.py "They was happy." --json
        """
    )
    parser.add_argument(
        "text", nargs="?", default=None,
        help="The text to analyze (wrap in quotes for phrases)."
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Run built-in demonstration examples."
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Output raw JSON report instead of formatted text."
    )

    args = parser.parse_args()

    if args.demo:
        run_demo()
        return

    if not args.text:
        parser.print_help()
        sys.exit(1)

    report = analyze_text(args.text, verbose=not args.json)

    if args.json:
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
