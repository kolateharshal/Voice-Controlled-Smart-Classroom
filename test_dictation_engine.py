"""
Automated Test Suite for Task 2: Complete Offline Voice-to-Code Dictation Engine.
Validates:
1. Python Dictionary Translations and Keyword Isolation.
2. Java Dictionary Translations and Keyword Isolation.
3. C++ Dictionary Translations and Keyword Isolation.
4. Universal Common Symbol Dictionary (Brackets, Operators, Punctuation, Numbers).
5. Action Command Interception in Dictation Mode.
6. Editor Operations & Cursor Control Rules.
"""

import unittest
import re
import json

# Mirror the JavaScript dictation mappings for automated test execution
COMMON_SYMBOLS = [
    ('open square bracket', '['), ('close square bracket', ']'),
    ('left square bracket', '['), ('right square bracket', ']'),
    ('open curly bracket', '{'), ('close curly bracket', '}'),
    ('open curly brace', '{'), ('close curly brace', '}'),
    ('open brace', '{'), ('close brace', '}'),
    ('left brace', '{'), ('right brace', '}'),
    ('open parenthesis', '('), ('close parenthesis', ')'),
    ('left parenthesis', '('), ('right parenthesis', ')'),
    ('open bracket', '('), ('close bracket', ')'),
    ('open paren', '('), ('close paren', ')'),
    ('left bracket', '('), ('right bracket', ')'),
    ('angle bracket open', '<'), ('angle bracket close', '>'),
    ('open angle bracket', '<'), ('close angle bracket', '>'),

    ('greater than or equal to', '>='), ('less than or equal to', '<='),
    ('greater than equals', '>='), ('less than equals', '<='),
    ('greater than equal', '>='), ('less than equal', '<='),
    ('greater equal', '>='), ('less equal', '<='),
    ('less than less than', '<<'), ('greater than greater than', '>>'),
    ('greater than', '>'), ('less than', '<'),
    ('equal equal', '=='), ('double equal', '=='), ('double equals', '=='),
    ('not equal', '!='), ('not equals', '!='),
    ('plus equals', '+='), ('plus equal', '+='),
    ('minus equals', '-='), ('minus equal', '-='),
    ('multiply equals', '*='), ('multiply equal', '*='),
    ('divide equals', '/='), ('divide equal', '/='),
    ('modulo equals', '%='), ('modulo equal', '%='),
    ('and equals', '&='), ('and equal', '&='),
    ('or equals', '|='), ('or equal', '|='),
    ('xor equals', '^='), ('xor equal', '^='),
    ('left shift equals', '<<='), ('left shift equal', '<<='),
    ('right shift equals', '>>='), ('right shift equal', '>>='),
    ('left shift', '<<'), ('right shift', '>>'),
    ('scope resolution', '::'), ('colon colon', '::'), ('double colon', '::'),
    ('right arrow', '->'), ('left arrow', '<-'), ('arrow', '->'),
    ('plus plus', '++'), ('minus minus', '--'),
    ('increment', '++'), ('decrement', '--'),
    ('logical and', '&&'), ('and and', '&&'),
    ('logical or', '||'), ('or or', '||'),
    ('logical not', '!'),
    ('power', '**'),

    ('equals', '='), ('equal', '='),
    ('plus', '+'), ('minus', '-'),
    ('multiply', '*'), ('times', '*'), ('asterisk', '*'),
    ('divide', '/'), ('slash', '/'), ('forward slash', '/'),
    ('modulo', '%'), ('modulus', '%'), ('percent', '%'),
    ('bitwise and', '&'), ('ampersand', '&'),
    ('bitwise or', '|'), ('bitwise xor', '^'), ('bitwise not', '~'),

    ('semicolon', ';'), ('semi colon', ';'),
    ('colon', ':'), ('comma', ','),
    ('dot', '.'), ('period', '.'),
    ('question mark', '?'),
    ('exclamation mark', '!'), ('exclamation', '!'),
    ('double hash', '##'), ('hash', '#'),
    ('dollar sign', '$'), ('dollar', '$'),
    ('at sign', '@'), ('at', '@'),
    ('backslash', '\\'), ('pipe', '|'),
    ('underscore', '_'), ('tilde', '~'), ('backtick', '`'),
    ('double quote', '"'), ('double quotes', '"'),
    ('single quote', "'"), ('single quotes', "'"), ('apostrophe', "'"),
    ('new line', '\n'), ('newline', '\n'), ('next line', '\n'), ('enter', '\n'),
    ('tab', '    '), ('indent', '    '),
    ('single space', ' '), ('space', ' '),

    ('zero', '0'), ('one', '1'), ('two', '2'), ('three', '3'), ('four', '4'),
    ('five', '5'), ('six', '6'), ('seven', '7'), ('eight', '8'), ('nine', '9'), ('ten', '10')
]

PYTHON_DICT = [
    ('define function', 'def '), ('define', 'def '), ('def', 'def '),
    ('classs', 'class '), ('class', 'class '),
    ('returns', 'return '), ('return', 'return '),
    ('print statement', 'print("")'), ('print', 'print'),
    ('else if', 'elif '), ('elif', 'elif '), ('else', 'else:\n    '),
    ('if', 'if '), ('for', 'for '), ('while', 'while '),
    ('import', 'import '), ('imported', 'import '), ('from', 'from '), ('as', 'as '),
    ('match', 'match '), ('case', 'case '),
    ('try', 'try:\n    '), ('except', 'except '), ('accept', 'except '), ('finally', 'finally:\n    '),
    ('raise', 'raise '), ('pass', 'pass'), ('passed', 'pass'), ('continue', 'continue'), ('break', 'break'),
    ('lambda', 'lambda '), ('lamda', 'lambda '), ('yield', 'yield '), ('yielded', 'yield '),
    ('global', 'global '), ('globally', 'global '), ('nonlocal', 'nonlocal '),
    ('assert', 'assert '), ('asserted', 'assert '),
    ('true', 'True'), ('false', 'False'), ('none', 'None'),
    ('with open', 'with open'), ('with', 'with '), ('async', 'async '), ('await', 'await '),
    ('input', 'input'), ('len', 'len'), ('range', 'range'),
    ('list', 'list'), ('tuple', 'tuple'), ('set', 'set'),
    ('dictionary', 'dict'), ('dict', 'dict'),
    ('self', 'self'), ('cell', 'self')
]

JAVA_DICT = [
    ('public class main', 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello Smart Classroom");\n    }\n}'),
    ('main method', 'public static void main(String[] args) {\n    \n}'),
    ('main function', 'public static void main(String[] args) {\n    \n}'),
    ('system out print line', 'System.out.println'),
    ('system out println', 'System.out.println'),
    ('system dot out dot print line', 'System.out.println'),
    ('system dot out dot println', 'System.out.println'),
    ('system dot out dot print', 'System.out.print'),
    ('print line', 'System.out.println'),
    ('println', 'System.out.println'),
    ('system out print', 'System.out.print'),
    ('array list', 'ArrayList'), ('arraylist', 'ArrayList'),
    ('hash map', 'HashMap'), ('hashmap', 'HashMap'),
    ('scanner', 'Scanner'), ('scannar', 'Scanner'),
    ('string', 'String'), ('stringg', 'String'),
    ('integer', 'Integer'), ('boolean', 'Boolean'),
    ('public', 'public '), ('private', 'private '), ('protected', 'protected '),
    ('class', 'class '), ('interface', 'interface '),
    ('extends', 'extends '), ('implements', 'implements '), ('abstract', 'abstract '),
    ('static', 'static '), ('final', 'final '), ('void', 'void '),
    ('new', 'new '), ('this', 'this'), ('super', 'super'),
    ('return', 'return '), ('package', 'package '), ('import', 'import '),
    ('throws', 'throws '), ('throw', 'throw '),
    ('try', 'try {\n    \n}'), ('catch', 'catch '), ('finally', 'finally {\n    \n}'),
    ('null', 'null'), ('true', 'true'), ('false', 'false')
]

CPP_DICT = [
    ('include iostream', '#include <iostream>\n'),
    ('hash include iostream', '#include <iostream>\n'),
    ('using namespace standard', 'using namespace std;\n'),
    ('using namespace standerd', 'using namespace std;\n'),
    ('using namespace std', 'using namespace std;\n'),
    ('namespace standard', 'namespace std'),
    ('namespace standerd', 'namespace std'),
    ('main function', 'int main() {\n    \n    return 0;\n}'),
    ('main method', 'int main() {\n    \n    return 0;\n}'),
    ('see out', 'cout'), ('c out', 'cout'), ('sea out', 'cout'), ('seeout', 'cout'), ('cout', 'cout'),
    ('see in', 'cin'), ('c in', 'cin'), ('sea in', 'cin'), ('seein', 'cin'), ('cin', 'cin'),
    ('and l', 'endl'), ('end l', 'endl'), ('endl', 'endl'),
    ('hash include', '#include '), ('include', '#include '),
    ('using', 'using '), ('namespace', 'namespace '), ('std', 'std'),
    ('int', 'int '), ('integer', 'int '),
    ('float', 'float '), ('double', 'double '),
    ('char', 'char '), ('character', 'char '),
    ('bool', 'bool '), ('boolean', 'bool '), ('void', 'void '),
    ('string', 'string '), ('vector', 'vector'),
    ('map', 'map'), ('set', 'set'), ('pair', 'pair'),
    ('const', 'const '), ('constexpr', 'constexpr '), ('auto', 'auto '),
    ('template', 'template '), ('class', 'class '),
    ('struct', 'struct '), ('structure', 'struct '),
    ('enum', 'enum '), ('enumeration', 'enum '), ('typedef', 'typedef '),
    ('return', 'return '), ('nullptr', 'nullptr'), ('null ptr', 'nullptr'),
    ('switch', 'switch '), ('case', 'case '), ('default', 'default:')
]

ACTION_COMMANDS = {
    # 1. Cursor Navigation
    'move left', 'cursor left', 'go left',
    'move right', 'cursor right', 'go right',
    'move up', 'cursor up', 'go up',
    'move down', 'cursor down', 'go down',
    'move to beginning', 'move to start', 'start of line', 'go to start of line', 'line start',
    'move to end', 'end of line', 'go to end of line', 'line end',
    'move one word left', 'move word left', 'cursor word left', 'prev word',
    'move one word right', 'move word right', 'cursor word right', 'next word',

    # 2. Word & Character Navigation
    'next word', 'previous word', 'move to next word', 'move to previous word',
    'start of word', 'beginning of word', 'end of word',
    'next character', 'previous character', 'move one character left', 'move one character right',
    'move char left', 'move char right',

    # 3. Selection Commands
    'select word', 'select current word',
    'select line', 'select current line', 'select all',
    'select next word', 'select previous word',
    'select paragraph', 'select block',

    # 4. Delete Commands
    'delete word', 'delete current word',
    'delete line', 'delete current line',
    'delete character', 'delete char', 'delete left', 'delete right', 'backspace',
    'delete selection', 'clear line', 'clear editor',

    # 5. Copy / Cut / Paste
    'copy', 'copy line', 'copy selection', 'copy code',
    'cut', 'cut line', 'cut code',
    'paste', 'paste below', 'paste above', 'paste code', 'paste clipboard',

    # 6. Duplication Commands
    'duplicate line', 'duplicate selection', 'duplicate current line',

    # 7. Comment Commands
    'comment line', 'uncomment line', 'toggle comment', 'comment selection', 'uncomment selection',
    'comment', 'uncomment',

    # 8. Undo / Redo
    'undo', 'undo last', 'redo', 'redo last',

    # 9. Find & Replace
    'find', 'find word', 'search', 'search variable', 'search function', 'search class',
    'replace', 'replace all', 'find and replace',

    # 10. Scroll Commands
    'scroll up', 'scroll down', 'page up', 'page down', 'scroll to top', 'scroll to bottom',

    # 11. Code Folding
    'fold', 'unfold', 'collapse', 'expand', 'collapse all', 'expand all', 'fold all', 'unfold all',

    # 12. File Commands
    'new file', 'open file', 'save', 'save file', 'save as', 'save code', 'save program', 'close file', 'rename file', 'open code history',

    # 13. Compiler Execution & Diagnostics
    'run', 'run code', 'run program', 'compile', 'compile program', 'compile code',
    'execute', 'execute code', 'execute program', 'start program',
    'debug', 'debug code', 'debug program', 'debug using ai', 'fix code', 'fix errors', 'ai debug',
    'explain code', 'optimize code', 'stop execution', 'restart',
    'clear output', 'clear terminal', 'show output', 'hide output',

    # 14. Language Selection
    'python mode', 'select python', 'switch to python', 'python',
    'java mode', 'select java', 'switch to java', 'java',
    'c plus plus mode', 'cpp mode', 'select c plus plus', 'switch to c plus plus', 'c plus plus', 'cpp',

    # 15. Dictation State Commands
    'start dictation', 'begin dictation', 'dictation mode',
    'stop dictation', 'end dictation', 'exit dictation',
    'pause dictation', 'resume dictation'
}


def parse_spoken_number(text):
    if not text:
        return None
    text_str = str(text).lower().strip()
    m = re.search(r'\b\d+\b', text_str)
    if m:
        return int(m.group(0))

    smalls = {
        'zero': 0, 'one': 1, 'first': 1, 'two': 2, 'second': 2, 'three': 3, 'third': 3,
        'four': 4, 'fourth': 4, 'five': 5, 'fifth': 5, 'six': 6, 'sixth': 6,
        'seven': 7, 'seventh': 7, 'eight': 8, 'eighth': 8, 'nine': 9, 'ninth': 9,
        'ten': 10, 'tenth': 10, 'eleven': 11, 'twelve': 12, 'thirteen': 13,
        'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
        'eighteen': 18, 'nineteen': 19
    }
    tens = {
        'twenty': 20, 'thirty': 30, 'forty': 40, 'fifty': 50,
        'sixty': 60, 'seventy': 70, 'eighty': 80, 'ninety': 90
    }

    words = re.split(r'[\s-]+', text_str)
    total = 0
    current = 0
    found = False

    for w in words:
        if w in smalls:
            current += smalls[w]
            found = True
        elif w in tens:
            current += tens[w]
            found = True
        elif w == 'hundred':
            current = (1 if current == 0 else current) * 100
            found = True
        elif w == 'thousand':
            total += (1 if current == 0 else current) * 1000
            current = 0
            found = True

    total += current
    return total if found else None


def resolve_line_jump(command_str, max_lines=100):
    m = re.match(r'^(?:move to line|go to line|jump to line|line)\s+(.+)$', command_str.strip().lower())
    if not m:
        return None
    num = parse_spoken_number(m.group(1))
    if num is None:
        return None
    # Clamp to [1, max_lines]
    return max(1, min(num, max_lines))


def build_vocab_converter(active_dict, common_symbols):
    # Combine active language dictionary + common symbols, sorted by length descending
    combined = list(active_dict) + list(common_symbols)
    combined.sort(key=lambda x: len(x[0]), reverse=True)
    
    lookup = {}
    patterns = []
    for phrase, repl in combined:
        key = phrase.lower().strip()
        if key not in lookup:
            lookup[key] = repl
            patterns.append(re.escape(key))
            
    master_pattern = re.compile(r'\b(?:' + '|'.join(patterns) + r')\b', re.IGNORECASE)
    return master_pattern, lookup


def convert_programming_vocab(text, lang='python'):
    if not text:
        return ''
    
    if lang == 'cpp':
        active_dict = CPP_DICT
    elif lang == 'java':
        active_dict = JAVA_DICT
    else:
        active_dict = PYTHON_DICT

    # 1. Pre-process Compound Spoken Numbers
    number_compound_regex = re.compile(r'\b(?:(?:one|two|three|four|five|six|seven|eight|nine|ten)?\s*hundred(?:\s*(?:and\s*)?(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)?(?:\s*(?:one|two|three|four|five|six|seven|eight|nine))?)?|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\s+(?:one|two|three|four|five|six|seven|eight|nine))\b', re.IGNORECASE)
    
    def repl_num(m):
        parsed = parse_spoken_number(m.group(0))
        return str(parsed) if parsed is not None else m.group(0)
        
    processed = number_compound_regex.sub(repl_num, text)

    # 2. String Literal Context Protection
    quote_pattern = re.compile(r'(?:double quote|double quotes|")([\s\S]*?)(?:double quote|double quotes|")|(?:single quote|single quotes|apostrophe|\')([\s\S]*?)(?:single quote|single quotes|apostrophe|\')', re.IGNORECASE)
    
    segments = []
    last_idx = 0
    for m in quote_pattern.finditer(processed):
        start, end = m.span()
        if start > last_idx:
            segments.append({'is_string': False, 'text': processed[last_idx:start]})
        quote_char = "'" if ('single' in m.group(0).lower() or "'" in m.group(0) or 'apostrophe' in m.group(0).lower()) else '"'
        inner = m.group(1) if m.group(1) is not None else m.group(2)
        segments.append({'is_string': True, 'quote_char': quote_char, 'text': inner or ''})
        last_idx = end
    if last_idx < len(processed):
        segments.append({'is_string': False, 'text': processed[last_idx:]})

    if not segments:
        segments.append({'is_string': False, 'text': processed})

    master_pattern, lookup = build_vocab_converter(active_dict, COMMON_SYMBOLS)
    
    def replace_token(match):
        token = match.group(0).lower()
        return lookup.get(token, match.group(0))

    final_parts = []
    for seg in segments:
        if seg['is_string']:
            final_parts.append(f"{seg['quote_char']}{seg['text'].strip()}{seg['quote_char']}")
        else:
            code_part = master_pattern.sub(replace_token, seg['text'])
            final_parts.append(code_part)

    result = ' '.join(final_parts)
    
    # Format bracket, quote, operator, and colon/comma spacing
    result = re.sub(r'(\w+)\s+\(', r'\1(', result)
    result = re.sub(r'\(\s+', '(', result)
    result = re.sub(r'\s+\)', ')', result)
    result = re.sub(r'\[\s+', '[', result)
    result = re.sub(r'\s+\]', ']', result)
    result = re.sub(r'\{\s+', '{', result)
    result = re.sub(r'\s+\}', '}', result)
    result = re.sub(r'\s*"\s*', '"', result)
    result = re.sub(r"\s*'\s*", "'", result)
    result = re.sub(r'\s+([;:,\)\]\}])', r'\1', result)
    result = re.sub(r'\s*;\s*', ';\n', result)
    result = re.sub(r'\s*,\s*', ', ', result)
    result = re.sub(r'[ ]{2,}', ' ', result)
    return result.strip()


class TestOfflineDictationEngine(unittest.TestCase):

    def test_spoken_number_parser(self):
        """Verify spoken numbers in units, tens, compounds, and hundreds are correctly parsed."""
        self.assertEqual(parse_spoken_number("five"), 5)
        self.assertEqual(parse_spoken_number("twenty"), 20)
        self.assertEqual(parse_spoken_number("twenty seven"), 27)
        self.assertEqual(parse_spoken_number("fifty"), 50)
        self.assertEqual(parse_spoken_number("ninety nine"), 99)
        self.assertEqual(parse_spoken_number("hundred"), 100)
        self.assertEqual(parse_spoken_number("one hundred"), 100)
        self.assertEqual(parse_spoken_number("one hundred twenty five"), 125)
        self.assertEqual(parse_spoken_number("42"), 42)

    def test_line_jump_resolution(self):
        """Verify line navigation variations resolve and clamp to valid line numbers."""
        self.assertEqual(resolve_line_jump("go to line five", max_lines=50), 5)
        self.assertEqual(resolve_line_jump("go to line twenty", max_lines=50), 20)
        self.assertEqual(resolve_line_jump("move to line fifty", max_lines=50), 50)
        self.assertEqual(resolve_line_jump("jump to line hundred", max_lines=50), 50) # Clamped to max_lines
        self.assertEqual(resolve_line_jump("line five", max_lines=50), 5)
        self.assertEqual(resolve_line_jump("line twenty", max_lines=50), 20)
        self.assertEqual(resolve_line_jump("line one hundred", max_lines=150), 100)

    def test_python_smart_corrections(self):
        """Test Python phonetic and misrecognition corrections."""
        # define -> def
        self.assertIn("def ", convert_programming_vocab("define foo open bracket close bracket colon", lang="python"))
        # classs -> class
        self.assertIn("class ", convert_programming_vocab("classs Student colon", lang="python"))
        # returns -> return
        self.assertIn("return ", convert_programming_vocab("returns x", lang="python"))
        # true, false, none -> True, False, None
        code = convert_programming_vocab("val equal true or false and none", lang="python")
        self.assertIn("True", code)
        self.assertIn("False", code)
        self.assertIn("None", code)
        # cell -> self
        self.assertIn("self", convert_programming_vocab("cell dot name equal name", lang="python"))

    def test_java_smart_corrections(self):
        """Test Java phonetic and misrecognition corrections."""
        # system out print line -> System.out.println
        code = convert_programming_vocab("system out print line open bracket double quote hi double quote close bracket semicolon", lang="java")
        self.assertIn("System.out.println", code)
        # system out print -> System.out.print
        code2 = convert_programming_vocab("system out print open bracket double quote hi double quote close bracket semicolon", lang="java")
        self.assertIn("System.out.print", code2)
        # scannar / scanner -> Scanner
        self.assertIn("Scanner", convert_programming_vocab("scanner input equal new scanner open bracket close bracket semicolon", lang="java"))
        # stringg / string -> String
        self.assertIn("String", convert_programming_vocab("string name equal double quote alice double quote semicolon", lang="java"))

    def test_cpp_smart_corrections(self):
        """Test C++ phonetic and misrecognition corrections."""
        # see out -> cout, and l -> endl
        code = convert_programming_vocab("see out less than less than double quote hello double quote less than less than and l semicolon", lang="cpp")
        self.assertIn("cout", code)
        self.assertIn("endl;", code)
        # see in -> cin
        self.assertIn("cin", convert_programming_vocab("see in greater than greater than x semicolon", lang="cpp"))
        # namespace standard -> namespace std
        self.assertIn("namespace std;", convert_programming_vocab("using namespace standard semicolon", lang="cpp"))

    def test_string_literal_context_protection(self):
        """Verify that programming keywords inside quotes are preserved as literal text."""
        code = convert_programming_vocab("print open bracket double quote print define classs double quote close bracket", lang="python")
        self.assertEqual(code, 'print("print define classs")')
        self.assertNotIn('print("print def class")', code)

    def test_compound_numbers_in_code(self):
        """Verify compound spoken numbers inside code statements convert to digits."""
        code = convert_programming_vocab("line twenty five", lang="python")
        self.assertIn("25", code)
        code2 = convert_programming_vocab("count plus equals ten", lang="python")
        self.assertIn("+= 10", code2)

    def test_python_dictionary_and_isolation(self):
        """Test Python keywords convert properly and do not contaminate with Java/C++ keywords."""
        code = convert_programming_vocab("define function calculate sum open bracket a comma b close bracket colon", lang="python")
        self.assertIn("def ", code)
        self.assertIn("(a, b):", code)
        self.assertNotIn("int ", code)
        self.assertNotIn("public ", code)

    def test_java_dictionary_and_isolation(self):
        """Test Java keywords convert properly and do not contaminate with Python/C++ keywords."""
        code = convert_programming_vocab("system out print line open bracket double quote smart classroom double quote close bracket semicolon", lang="java")
        self.assertIn("System.out.println", code)
        self.assertIn('("smart classroom");', code)
        self.assertNotIn("def ", code)
        self.assertNotIn("cout", code)

    def test_cpp_dictionary_and_isolation(self):
        """Test C++ keywords convert properly and do not contaminate with Python/Java keywords."""
        code = convert_programming_vocab("include iostream using namespace std", lang="cpp")
        self.assertIn("#include <iostream>", code)
        self.assertIn("using namespace std;", code)

    def test_common_symbols_brackets_operators_numbers(self):
        """Test all universal symbols: brackets, operators, punctuation, numbers."""
        # Brackets
        self.assertEqual(convert_programming_vocab("open bracket x close bracket", lang="python"), "(x)")
        self.assertEqual(convert_programming_vocab("open square bracket one comma two close square bracket", lang="python"), "[1, 2]")
        self.assertEqual(convert_programming_vocab("open curly bracket close curly bracket", lang="python"), "{}")

        # Comparison & Assignment Operators
        self.assertIn("==", convert_programming_vocab("a equal equal b", lang="python"))
        self.assertIn("!=", convert_programming_vocab("a not equal b", lang="python"))
        self.assertIn(">=", convert_programming_vocab("a greater than or equal to b", lang="python"))
        self.assertIn("<=", convert_programming_vocab("a less than or equal to b", lang="python"))
        self.assertIn("+=", convert_programming_vocab("count plus equals one", lang="python"))
        self.assertIn("-=", convert_programming_vocab("count minus equals one", lang="python"))
        self.assertIn("*=", convert_programming_vocab("count multiply equals two", lang="python"))
        self.assertIn("/=", convert_programming_vocab("count divide equals two", lang="python"))
        self.assertIn("++", convert_programming_vocab("i plus plus", lang="cpp"))
        self.assertIn("--", convert_programming_vocab("i decrement", lang="cpp"))
        self.assertIn("&&", convert_programming_vocab("a logical and b", lang="python"))
        self.assertIn("||", convert_programming_vocab("a logical or b", lang="python"))
        self.assertIn("->", convert_programming_vocab("ptr arrow member", lang="cpp"))
        self.assertIn("::", convert_programming_vocab("std scope resolution cout", lang="cpp"))

        # Numbers 0-10
        nums = convert_programming_vocab("zero one two three four five six seven eight nine ten", lang="python")
        self.assertEqual(nums, "0 1 2 3 4 5 6 7 8 9 10")

    def test_action_command_interception(self):
        """Verify that all 22 command categories are registered as action interceptors."""
        required_categories = [
            # 1. Cursor Navigation
            "move left", "cursor right", "go up", "move down", "move to beginning", "move to end", "start of line", "end of line",
            # 2. Word & Char Navigation
            "next word", "previous word", "start of word", "end of word", "next character", "previous character",
            # 3. Selection
            "select word", "select current word", "select line", "select current line", "select all", "select next word", "select previous word", "select paragraph", "select block",
            # 4. Deletion
            "delete word", "delete current word", "delete line", "delete current line", "delete character", "delete left", "delete right", "delete selection", "clear line", "clear editor",
            # 5. Copy / Cut / Paste
            "copy", "copy line", "copy selection", "cut", "cut line", "paste", "paste below", "paste above",
            # 6. Duplication
            "duplicate line", "duplicate selection", "duplicate current line",
            # 7. Commenting
            "comment line", "uncomment line", "toggle comment", "comment selection", "uncomment selection",
            # 8. Undo / Redo
            "undo", "undo last", "redo", "redo last",
            # 9. Find & Replace
            "find", "find word", "search", "search variable", "search function", "search class", "replace", "replace all", "find and replace",
            # 10. Scroll
            "scroll up", "scroll down", "page up", "page down", "scroll to top", "scroll to bottom",
            # 11. Folding
            "fold", "unfold", "collapse", "expand", "collapse all", "expand all",
            # 12. File & Compiler
            "new file", "open file", "save", "save file", "save as", "close file", "rename file",
            "run", "run code", "compile", "compile program", "execute", "execute program", "start program",
            "debug", "debug code", "debug program", "stop execution", "restart", "clear output", "show output", "hide output",
            # 13. Dictation Control
            "start dictation", "stop dictation", "pause dictation", "resume dictation"
        ]
        for cmd in required_categories:
            self.assertIn(cmd, ACTION_COMMANDS, f"Required editor action command '{cmd}' must be in ACTION_COMMANDS")


if __name__ == "__main__":
    unittest.main()
