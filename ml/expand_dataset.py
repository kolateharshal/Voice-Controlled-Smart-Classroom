"""
Dataset Expansion and Enrichment Utility (Task 11)
Ensures 20-30 diverse, natural speech variations for all intents, including all programming language switches.
"""

import os
import pandas as pd

CSV_PATH = os.path.join(os.path.dirname(__file__), 'dataset', 'intent_dataset.csv')

EXPANSION_DATA = {
    # ── Language Selection & Phonetic Variants ───────────────────────────
    "SELECT_JAVA": [
        "select java", "java mode", "switch to java", "java mod", "java moad", "java mote",
        "java mood", "java model", "switch java", "choose java", "java language", "enable java",
        "use java", "code in java", "java program", "java coding mode", "set java mode",
        "activate java", "java please", "can you switch to java", "select java language",
        "change language to java", "switch editor to java", "java editor", "open java", "turn on java mode"
    ],
    "SELECT_PYTHON": [
        "select python", "python mode", "switch to python", "python mod", "python moad",
        "python mote", "python mood", "python model", "switch python", "choose python",
        "python language", "enable python", "use python", "code in python", "python program",
        "python coding mode", "set python mode", "activate python", "python please",
        "can you switch to python", "select python language", "change language to python",
        "switch editor to python", "python editor", "open python", "turn on python mode"
    ],
    "SELECT_CPP": [
        "select c plus plus", "c plus plus mode", "switch to c plus plus", "c plus plus mod",
        "c plus plus moad", "cpp mode", "cpp mod", "cpp moad", "cpp mote", "switch cpp",
        "select cpp", "c plus plus language", "cpp language", "c plus plus please", "cpp please",
        "code in c plus plus", "code in cpp", "c mode", "c mod", "switch to cpp", "switch to c++",
        "change language to c++", "change editor to c++", "switch language to c++",
        "can you switch to c plus plus", "activate c plus plus", "choose cpp", "set cpp mode"
    ],
    "SELECT_C": [
        "select c", "c mode", "switch to c", "c mod", "c moad", "choose c", "c language",
        "enable c", "use c", "code in c", "c program", "c coding mode", "set c mode",
        "activate c", "c please", "change language to c", "switch editor to c", "c editor",
        "open c", "turn on c mode", "switch to c language", "program in c", "c code"
    ],
    "SELECT_CSHARP": [
        "select c sharp", "select csharp", "c sharp mode", "csharp mode", "switch to c sharp",
        "switch to csharp", "c sharp mod", "csharp mod", "choose c sharp", "c sharp language",
        "csharp language", "enable c sharp", "use c sharp", "code in c sharp", "c sharp program",
        "set c sharp mode", "activate c sharp", "c sharp please", "change language to c sharp",
        "switch editor to c sharp", "c sharp editor", "turn on c sharp mode", "csharp please"
    ],
    "SELECT_JS": [
        "select javascript", "select js", "javascript mode", "js mode", "switch to javascript",
        "switch to js", "javascript mod", "js mod", "choose javascript", "javascript language",
        "js language", "enable javascript", "use javascript", "code in javascript", "javascript program",
        "set javascript mode", "activate javascript", "javascript please", "change language to javascript",
        "switch editor to javascript", "javascript editor", "turn on javascript mode", "js please"
    ],
    "SELECT_TS": [
        "select typescript", "select ts", "typescript mode", "ts mode", "switch to typescript",
        "switch to ts", "typescript mod", "ts mod", "choose typescript", "typescript language",
        "ts language", "enable typescript", "use typescript", "code in typescript", "typescript program",
        "set typescript mode", "activate typescript", "typescript please", "change language to typescript",
        "switch editor to typescript", "typescript editor", "turn on typescript mode", "ts please"
    ],
    "SELECT_HTML": [
        "select html", "html mode", "switch to html", "html mod", "html moad", "choose html",
        "html language", "enable html", "use html", "code in html", "html markup", "set html mode",
        "activate html", "html please", "change language to html", "switch editor to html",
        "html editor", "open html", "turn on html mode", "write html", "html document"
    ],
    "SELECT_CSS": [
        "select css", "css mode", "switch to css", "css mod", "css moad", "choose css",
        "css language", "enable css", "use css", "code in css", "css stylesheet", "set css mode",
        "activate css", "css please", "change language to css", "switch editor to css",
        "css editor", "open css", "turn on css mode", "write css", "css styles"
    ],
    "SELECT_JSON": [
        "select json", "json mode", "switch to json", "json mod", "json moad", "choose json",
        "json language", "enable json", "use json", "code in json", "json format", "set json mode",
        "activate json", "json please", "change language to json", "switch editor to json",
        "json editor", "open json", "turn on json mode", "write json", "json data"
    ],
    "SELECT_SQL": [
        "select sql", "sql mode", "switch to sql", "sql mod", "sql moad", "choose sql",
        "sql language", "enable sql", "use sql", "code in sql", "sql query", "set sql mode",
        "activate sql", "sql please", "change language to sql", "switch editor to sql",
        "sql editor", "open sql", "turn on sql mode", "write sql", "database sql mode"
    ],
    "SELECT_GO": [
        "select go", "go mode", "golang mode", "switch to go", "switch to golang", "go mod",
        "golang mod", "choose go", "go language", "golang language", "enable go", "use go",
        "code in go", "go program", "set go mode", "activate go", "go please",
        "change language to go", "switch editor to go", "go editor", "open go", "turn on go mode"
    ],
    "SELECT_RUST": [
        "select rust", "rust mode", "switch to rust", "rust mod", "rust moad", "choose rust",
        "rust language", "enable rust", "use rust", "code in rust", "rust program", "set rust mode",
        "activate rust", "rust please", "change language to rust", "switch editor to rust",
        "rust editor", "open rust", "turn on rust mode", "code in rust language", "rust developer mode"
    ],

    # ── Fullscreen & Window Commands ─────────────────────────────────────
    "FULLSCREEN": [
        "fullscreen", "full screen", "enter fullscreen", "open fullscreen", "make fullscreen",
        "fullscreen mode", "fullscreen mod", "full screen mode", "full screen mod",
        "presentation fullscreen", "presentation full screen", "maximize presentation",
        "go full screen", "expand to fullscreen", "maximize screen", "fullscreen view",
        "enable fullscreen", "full display", "please go fullscreen", "turn on fullscreen"
    ],
    "EXIT_FULLSCREEN": [
        "exit fullscreen", "leave fullscreen", "exit full screen", "leave full screen",
        "unfullscreen", "close fullscreen", "exit presentation fullscreen", "minimize fullscreen",
        "out of fullscreen", "normal screen", "restore screen", "standard view", "exit full view",
        "leave fullscreen mode", "turn off fullscreen", "stop fullscreen", "close full screen",
        "quit fullscreen", "back to normal screen", "disable fullscreen"
    ],

    # ── Scrolling Commands ───────────────────────────────────────────────
    "SCROLL_DOWN": [
        "scroll down", "scroll down page", "scroll downwards", "scroll down the page",
        "scroll down view", "page scroll down", "scroll the screen down", "nudge down",
        "move view down", "scroll down a bit", "scroll downward", "scroll page down",
        "please scroll down", "can you scroll down", "scroll down screen", "scroll lower",
        "drift down", "scroll down please", "page down scroll", "downward scroll"
    ],
    "SCROLL_UP": [
        "scroll up", "scroll up page", "scroll upwards", "scroll up the page",
        "scroll up view", "page scroll up", "scroll the screen up", "nudge up",
        "move view up", "scroll up a bit", "scroll upward", "scroll page up",
        "please scroll up", "can you scroll up", "scroll up screen", "scroll higher",
        "drift up", "scroll up please", "page up scroll", "upward scroll"
    ],

    # ── Monaco Line Insertion / Splitting / Dictation Newline ────────────
    "SPLIT_LINE": [
        "split line", "break line", "new line", "next line", "go to next line", "insert new line",
        "press enter", "line break", "add new line", "start next line", "enter", "insert line",
        "add line", "create new line", "break statement", "split current line", "hit enter",
        "newline here", "newline please", "divide line", "split code line", "enter key", "add row"
    ],
    "NEXT_LINE": [
        "next line", "cursor next line", "move to next line", "go to next line", "jump to next line",
        "down one line", "move down one line", "one line down", "step to next line", "advance line",
        "cursor down line", "go down a line", "next row", "move to line below", "jump to line below",
        "please go to next line", "can you go to next line", "cursor to next line", "shift down one line",
        "drop one line"
    ]
}

def expand():
    df = pd.read_csv(CSV_PATH)
    print(f"Initial Dataset: {len(df)} rows across {df['intent'].nunique()} intents.")

    # Convert existing dataset to set of (text, intent)
    existing_pairs = set(zip(df['text'].str.strip().str.lower(), df['intent'].str.strip()))

    new_records = []
    for intent, utterances in EXPANSION_DATA.items():
        for utt in utterances:
            clean_utt = utt.strip().lower()
            if (clean_utt, intent) not in existing_pairs:
                new_records.append({'text': clean_utt, 'intent': intent})
                existing_pairs.add((clean_utt, intent))

    if new_records:
        df_new = pd.DataFrame(new_records)
        df_combined = pd.concat([df, df_new], ignore_index=True)
        # Drop any pure duplicates
        df_combined = df_combined.drop_duplicates(subset=['text', 'intent'])
        df_combined.to_csv(CSV_PATH, index=False)
        print(f"Added {len(new_records)} new variations.")
        print(f"Updated Dataset: {len(df_combined)} rows across {df_combined['intent'].nunique()} intents.")
    else:
        print("Dataset already contains all expanded variations.")

if __name__ == '__main__':
    expand()
