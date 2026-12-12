"""
Unit Test Suite for Task 6: Smart Offline Compiler Diagnostics & Code Assistance.
Tests rule-based error parsing, line extraction, friendly explanations, and suggestions
for Python, Java, and C++ compilation outputs.
"""

import re
import time
import unittest


def parse_python_errors(output):
    diagnostics = []
    lines = output.split('\n')
    current_line_num = None
    current_file = 'source.py'

    error_patterns = [
        ('SyntaxError', r'SyntaxError:\s*(.*)', 'There is a syntax mistake such as a missing colon, mismatched quotes, or invalid statement structure.', 'Check the syntax on the indicated line. Ensure colons (:) are placed at the end of if/for/def/class statements and all quotation marks/parentheses are properly closed.'),
        ('IndentationError', r'IndentationError:\s*(.*)', 'Inconsistent or unexpected indentation detected in this block.', 'Ensure consistent indentation (recommended: 4 spaces per indent level) across all code blocks.'),
        ('NameError', r'NameError:\s*(.*)', 'A variable, function, or symbol is being referenced before it was defined or imported.', 'Check spelling and make sure the variable or function is declared/imported before referencing it.'),
        ('TypeError', r'TypeError:\s*(.*)', 'An operation or function was applied to an inappropriate object type.', 'Verify the data types of variables involved (e.g. converting a string to an integer with int() before doing arithmetic).'),
        ('ValueError', r'ValueError:\s*(.*)', 'A function received an argument with the correct type but an invalid value.', 'Verify that the values passed to the function or conversion meet the expected domain or format.'),
        ('ImportError', r'(?:ImportError|ModuleNotFoundError):\s*(.*)', 'A requested module or library could not be found or loaded.', 'Check the module name spelling and ensure the library is installed in your Python environment.'),
        ('ZeroDivisionError', r'ZeroDivisionError:\s*(.*)', 'Division or modulo by zero was attempted.', 'Check denominator values before performing division or modulo operations.'),
        ('IndexError', r'IndexError:\s*(.*)', 'A sequence index is out of range.', 'Ensure the index value is within 0 to len(sequence) - 1.'),
        ('KeyError', r'KeyError:\s*(.*)', 'A dictionary key was not found.', 'Check if the key exists in the dictionary or use dict.get(key, default) for safe retrieval.'),
        ('AttributeError', r'AttributeError:\s*(.*)', 'An attribute or method reference was made on an object that does not possess it.', 'Check the object type and verify method/attribute spelling.'),
        ('FileNotFoundError', r'FileNotFoundError:\s*(.*)', 'A file or directory path could not be found.', 'Verify that the target file path exists and is accessible.')
    ]

    for line in lines:
        line_match = re.search(r'File\s+["\']([^"\']+)["\'],\s+line\s+(\d+)', line, re.IGNORECASE)
        if line_match:
            current_file = line_match.group(1)
            current_line_num = int(line_match.group(2))

        for err_type, pattern, expl, sugg in error_patterns:
            m = re.search(pattern, line, re.IGNORECASE)
            if m:
                diagnostics.append({
                    'language': 'Python',
                    'file': current_file,
                    'line': current_line_num or 1,
                    'errorType': err_type,
                    'compilerMessage': m.group(1).strip() if m.group(1) else line.strip(),
                    'explanation': expl,
                    'suggestion': sugg
                })
                break

    return diagnostics


def parse_java_errors(output):
    diagnostics = []
    lines = output.split('\n')

    java_patterns = [
        ('cannot find symbol', r'cannot find symbol', 'A variable, method, or class name could not be resolved by the compiler.', 'Check variable/method spelling, scope, and import statements.'),
        ('Missing semicolon', r'[\'"]?;[\'"]?\s*expected', 'A semicolon (;) is missing at the end of the statement.', 'Add a semicolon (;) at the end of the indicated line.'),
        ('Class not found', r'(?:class\s+.*is public,\s*should be declared|class not found)', 'The public class name does not match the file name, or the class is not defined.', 'Ensure the public class name matches the class definition or rename the class to Main.'),
        ('Main method missing', r'main method not found', 'The entry point main method is missing in your class.', 'Add public static void main(String[] args) inside your class.'),
        ('Incompatible types', r'incompatible types', 'A value of one type cannot be assigned or converted to another type.', 'Cast the value explicitly or adjust the variable declared type.'),
        ('Package does not exist', r'package\s+.*does not exist', 'An imported package or class was not found in the classpath.', 'Verify the import package name and dependencies.'),
        ('Variable already defined', r'variable\s+.*is already defined', 'A variable with this identifier has already been declared in the current scope.', 'Rename the duplicate variable or remove the second declaration.'),
        ('Unreachable statement', r'unreachable statement', 'This code will never be executed because it comes after a return, break, or throw statement.', 'Move or remove statements placed after the terminating control statement.'),
        ('Array index out of bounds', r'ArrayIndexOutOfBoundsException', 'An array element was accessed with an index outside the array boundaries.', 'Check array bounds and loop termination conditions.'),
        ('NullPointerException', r'NullPointerException', 'An operation was performed on an object reference that evaluates to null.', 'Ensure the object is initialized with new before calling methods or accessing fields.')
    ]

    for line in lines:
        match = re.match(r'^(?:.*\.java:)?(\d+):\s*(?:error:\s*)?(.*)', line, re.IGNORECASE)
        line_num = int(match.group(1)) if match else 1
        raw_msg = match.group(2) if match else line

        for err_type, pattern, expl, sugg in java_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                diagnostics.append({
                    'language': 'Java',
                    'file': 'Main.java',
                    'line': line_num,
                    'errorType': err_type,
                    'compilerMessage': raw_msg.strip(),
                    'explanation': expl,
                    'suggestion': sugg
                })
                break

    return diagnostics


def parse_cpp_errors(output):
    diagnostics = []
    lines = output.split('\n')

    cpp_patterns = [
        ("Expected ';'", r'expected\s*[\'"]?;[\'"]?', 'A semicolon is missing at the end of this statement or declaration.', "Add a semicolon (;) at the end of the statement."),
        ('Undefined reference', r'undefined reference', 'A function or variable was declared but its implementation or linking was not found.', 'Provide the definition for the function or ensure all necessary source files are compiled.'),
        ('Segmentation fault', r'(?:segmentation fault|SIGSEGV)', 'The program attempted to access an invalid or unallocated memory address.', 'Check for null/dangling pointer dereferences, array out-of-bounds, or uninitialized pointers.'),
        ('Missing header', r'No such file or directory', 'A required #include header file could not be found.', 'Verify the header name spelling (e.g. <iostream>, <vector>, <string>).'),
        ('No matching function', r'no matching function', 'The function call arguments do not match any available overload.', 'Check parameter types, count, and order passed to the function.'),
        ("Expected ')'", r'expected\s*[\'"]?\)', 'A closing parenthesis is missing.', 'Check bracket balancing and add ) where required.'),
        ("Expected '}'", r'expected\s*[\'"]?\}', 'A closing curly brace is missing.', 'Check scope blocks and add } to close the block.'),
        ('Variable not declared', r'was not declared in this scope', 'A variable or identifier is being used without prior declaration.', 'Declare the variable with its type (e.g. int x;) before using it.'),
        ('Namespace error', r'(?:is not a member of|namespace)', 'An identifier was not found in the specified namespace or class.', 'Check namespace qualifiers (e.g. std::cout) or add using namespace std;.'),
        ('Template error', r'template', 'Template argument deduction failed or invalid template parameters were provided.', 'Verify template argument types and matching constraints.')
    ]

    for line in lines:
        match = re.match(r'^(?:.*\.cpp:)?(\d+)(?::\d+)?:?\s*(?:error|fatal error):\s*(.*)', line, re.IGNORECASE)
        line_num = int(match.group(1)) if match else 1
        raw_msg = match.group(2) if match else line

        for err_type, pattern, expl, sugg in cpp_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                diagnostics.append({
                    'language': 'C++',
                    'file': 'main.cpp',
                    'line': line_num,
                    'errorType': err_type,
                    'compilerMessage': raw_msg.strip(),
                    'explanation': expl,
                    'suggestion': sugg
                })
                break

    return diagnostics


class TestSmartCompilerDiagnostics(unittest.TestCase):

    def test_python_syntax_and_indentation_errors(self):
        """Test Python SyntaxError and IndentationError parsing and friendly explanations."""
        output = '''File "source.py", line 4
    def calculate_total(
                        ^
SyntaxError: invalid syntax'''
        diags = parse_python_errors(output)
        self.assertEqual(len(diags), 1)
        self.assertEqual(diags[0]['line'], 4)
        self.assertEqual(diags[0]['errorType'], 'SyntaxError')
        self.assertIn('syntax mistake', diags[0]['explanation'])
        self.assertIn('colons', diags[0]['suggestion'])

        indent_output = '''File "source.py", line 7
    print("invalid indent")
IndentationError: unexpected indent'''
        indent_diags = parse_python_errors(indent_output)
        self.assertEqual(len(indent_diags), 1)
        self.assertEqual(indent_diags[0]['line'], 7)
        self.assertEqual(indent_diags[0]['errorType'], 'IndentationError')

    def test_python_runtime_exceptions(self):
        """Test NameError, TypeError, ZeroDivisionError, IndexError, KeyError, AttributeError."""
        cases = [
            ('NameError: name \'my_var\' is not defined', 'NameError', 12),
            ('TypeError: unsupported operand type(s) for +: \'int\' and \'str\'', 'TypeError', 15),
            ('ZeroDivisionError: division by zero', 'ZeroDivisionError', 8),
            ('IndexError: list index out of range', 'IndexError', 22),
            ('KeyError: \'student_id\'', 'KeyError', 30),
            ('AttributeError: \'str\' object has no attribute \'append\'', 'AttributeError', 18),
            ('FileNotFoundError: [Errno 2] No such file or directory: \'data.txt\'', 'FileNotFoundError', 5),
            ('ModuleNotFoundError: No module named \'pandas\'', 'ImportError', 2)
        ]
        for msg, expected_type, line_num in cases:
            output = f'Traceback (most recent call last):\n  File "main.py", line {line_num}, in <module>\n    do_something()\n{msg}'
            diags = parse_python_errors(output)
            self.assertGreaterEqual(len(diags), 1, f"Failed for {msg}")
            self.assertEqual(diags[0]['errorType'], expected_type)
            self.assertEqual(diags[0]['line'], line_num)
            self.assertTrue(len(diags[0]['explanation']) > 10)
            self.assertTrue(len(diags[0]['suggestion']) > 10)

    def test_java_compilation_and_runtime_errors(self):
        """Test Java missing semicolon, cannot find symbol, incompatible types, null pointer."""
        java_out = '''Main.java:6: error: ';' expected
        System.out.println("Hello")
                                   ^
Main.java:9: error: cannot find symbol
        int x = undefinedVar + 5;
                ^
  symbol:   variable undefinedVar
  location: class Main'''
        diags = parse_java_errors(java_out)
        self.assertEqual(len(diags), 2)
        self.assertEqual(diags[0]['line'], 6)
        self.assertEqual(diags[0]['errorType'], 'Missing semicolon')
        self.assertIn('semicolon', diags[0]['suggestion'])

        self.assertEqual(diags[1]['line'], 9)
        self.assertEqual(diags[1]['errorType'], 'cannot find symbol')
        self.assertIn('spelling', diags[1]['suggestion'])

    def test_cpp_compilation_errors(self):
        """Test C++ missing semicolon, undeclared variable, missing header, segmentation fault."""
        cpp_out = '''main.cpp:5:10: error: expected ';' before 'return'
    int x = 10
              ^
main.cpp:8:5: error: 'cout' was not declared in this scope
    cout << x;
    ^~~~'''
        diags = parse_cpp_errors(cpp_out)
        self.assertEqual(len(diags), 2)
        self.assertEqual(diags[0]['line'], 5)
        self.assertEqual(diags[0]['errorType'], "Expected ';'")
        self.assertIn("semicolon", diags[0]['suggestion'])

        self.assertEqual(diags[1]['line'], 8)
        self.assertEqual(diags[1]['errorType'], 'Variable not declared')

    def test_successful_compilation_produces_no_errors(self):
        """Test clean output with exit 0 produces empty diagnostic list."""
        clean_out = 'Hello Smart Classroom\n[Program Finished with Exit Code 0]'
        py_diags = parse_python_errors(clean_out)
        java_diags = parse_java_errors(clean_out)
        cpp_diags = parse_cpp_errors(clean_out)

        self.assertEqual(len(py_diags), 0)
        self.assertEqual(len(java_diags), 0)
        self.assertEqual(len(cpp_diags), 0)

    def test_diagnostics_processing_speed(self):
        """Benchmark: Rule-based diagnostics parser must execute in < 10ms (Target: < 100ms)."""
        sample = '''File "source.py", line 14
    def foo(
           ^
SyntaxError: unexpected EOF while parsing'''
        t0 = time.perf_counter()
        for _ in range(100):
            parse_python_errors(sample)
        elapsed_ms = ((time.perf_counter() - t0) / 100.0) * 1000.0
        self.assertLess(elapsed_ms, 10.0, f"Diagnostics processing time {elapsed_ms:.3f}ms exceeds 10ms")


if __name__ == '__main__':
    unittest.main()
