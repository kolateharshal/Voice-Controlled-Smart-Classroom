"""
Unit & Integration Test Suite for AI Code Debugger (Phase 6).
Tests Python, Java, and C++ error detection, Markdown output formatting,
clean code review, and Flask /ai/debug API endpoints.
"""

import unittest
from app import create_app
from backend.ai_debug import (
    analyze_python_code, analyze_java_code, analyze_cpp_code,
    debug_code, generate_local_ai_fallback, validate_ai_language
)

class TestAIDebugger(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()
        self.app_ctx = self.app.app_context()
        self.app_ctx.push()

    def tearDown(self):
        self.app_ctx.pop()

    def test_01_language_validation(self):
        """Test language validation for Python, C++, and Java."""
        self.assertEqual(validate_ai_language('python'), 'python')
        self.assertEqual(validate_ai_language('Python'), 'python')
        self.assertEqual(validate_ai_language('cpp'), 'cpp')
        self.assertEqual(validate_ai_language('c++'), 'cpp')
        self.assertEqual(validate_ai_language('C++'), 'cpp')
        self.assertEqual(validate_ai_language('java'), 'java')
        self.assertEqual(validate_ai_language('Java'), 'java')

        with self.assertRaises(ValueError):
            validate_ai_language('javascript')
        with self.assertRaises(ValueError):
            validate_ai_language('')

    def test_02_python_syntax_error_debugging(self):
        """Test Python code with missing colon."""
        code = "def calculate_sum(a, b)\n    return a + b\n"
        analysis = analyze_python_code(code)
        self.assertTrue(analysis['has_error'])
        self.assertIn('Syntax Error', analysis['error_type'])
        self.assertEqual(analysis['line_number'], 1)
        self.assertIn('colon', analysis['problem'].lower())
        self.assertIn('def calculate_sum(a, b):', analysis['corrected_code'])

        res = generate_local_ai_fallback('Debug', 'python', source_code=code)
        self.assertIn('## Error Analysis', res)
        self.assertIn('## Explanation', res)
        self.assertIn('## Suggested Fix', res)
        self.assertIn('## Corrected Code', res)
        self.assertIn('```python', res)
        self.assertIn('## Additional Suggestions', res)
        self.assertIn('Time Complexity', res)
        self.assertIn('Space Complexity', res)

    def test_03_python_clean_code(self):
        """Test Python clean code returns clean message and code review."""
        code = "def fibonacci(n):\n    if n <= 1:\n        return n\n    return fibonacci(n-1) + fibonacci(n-2)\n"
        analysis = analyze_python_code(code)
        self.assertFalse(analysis['has_error'])

        res = generate_local_ai_fallback('Debug', 'python', source_code=code)
        self.assertIn('The program contains no compilation or syntax errors.', res)
        self.assertIn('## Code Review', res)
        self.assertIn('## Performance Suggestions', res)
        self.assertIn('## Readability Suggestions', res)
        self.assertIn('## Security Suggestions', res)
        self.assertIn('## Best Practices', res)

    def test_04_java_missing_semicolon(self):
        """Test Java missing semicolon detection and correction."""
        code = "public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello\")\n    }\n}"
        analysis = analyze_java_code(code)
        self.assertTrue(analysis['has_error'])
        self.assertIn('Semicolon', analysis['error_type'])
        self.assertEqual(analysis['line_number'], 3)
        self.assertIn(';', analysis['corrected_code'])

        res = generate_local_ai_fallback('Debug', 'java', source_code=code)
        self.assertIn('## Error Analysis', res)
        self.assertIn('## Explanation', res)
        self.assertIn('```java', res)

    def test_05_java_missing_scanner_import(self):
        """Test Java missing Scanner import."""
        code = "public class Main {\n    public static void main(String[] args) {\n        Scanner sc = new Scanner(System.in);\n    }\n}"
        analysis = analyze_java_code(code)
        self.assertTrue(analysis['has_error'])
        self.assertIn('Import', analysis['error_type'])
        self.assertIn('import java.util.Scanner;', analysis['corrected_code'])

    def test_06_cpp_missing_header_and_namespace(self):
        """Test C++ missing iostream and namespace detection."""
        code = "int main() {\n    cout << \"Hello World\" << endl;\n    return 0;\n}"
        analysis = analyze_cpp_code(code)
        self.assertTrue(analysis['has_error'])
        self.assertIn('#include <iostream>', analysis['corrected_code'])

        res = generate_local_ai_fallback('Debug', 'cpp', source_code=code)
        self.assertIn('## Error Analysis', res)
        self.assertIn('```cpp', res)

    def test_07_debug_code_function_execution(self):
        """Test debug_code function returns structured dict with history_id."""
        code = "def greet(name)\n    print('Hello ' + name)\n"
        res = debug_code(user_id=1, source_code=code, language='python', compiler_error='SyntaxError: invalid syntax')
        self.assertTrue(res['success'])
        self.assertEqual(res['request_type'], 'Debug')
        self.assertEqual(res['language'], 'python')
        self.assertTrue(len(res['ai_response']) > 50)
        self.assertIn('## Error Analysis', res['ai_response'])
        self.assertIsNotNone(res['history_id'])

    def test_08_flask_ai_debug_endpoint(self):
        """Test /ai/debug API endpoint via Flask test client."""
        # Login test user
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'test_user'

        payload = {
            'source_code': 'def test():\n    x = 10 / 0\n    return x\n',
            'language': 'python',
            'compiler_error': 'ZeroDivisionError: division by zero'
        }
        response = self.client.post('/ai/debug', json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('## Error Analysis', data['ai_response'])
        self.assertIn('ZeroDivisionError', data['ai_response'])

    def test_09_python_typo_prit_to_print(self):
        """Test Python typo 'prit' is identified and corrected to 'print' with short 1-2 sentence problem explanation."""
        code = 'prit("Hello")'
        res = debug_code(user_id=1, source_code=code, language='python', compiler_error="NameError: name 'prit' is not defined")
        self.assertTrue(res['success'])
        self.assertIn('prit', res['problem'])
        self.assertIn('print', res['problem'])
        self.assertEqual(res['corrected_code'].strip(), 'print("Hello")')
        self.assertNotEqual(res['corrected_code'].strip(), code.strip())

    def test_10_java_missing_semicolon_exact(self):
        """Test Java missing semicolon on System.out.println is detected and fixed with semicolon added."""
        code = 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello")\n    }\n}'
        res = debug_code(user_id=1, source_code=code, language='java', compiler_error="Main.java:3: error: ';' expected")
        self.assertTrue(res['success'])
        self.assertIn('semicolon', res['problem'].lower())
        self.assertIn('System.out.println("Hello");', res['corrected_code'])
        self.assertNotEqual(res['corrected_code'].strip(), code.strip())

    def test_11_cpp_missing_semicolon_exact(self):
        """Test C++ missing semicolon on cout is detected and fixed with semicolon added."""
        code = '#include <iostream>\nusing namespace std;\nint main() {\n    cout<<"Hello"\n    return 0;\n}'
        res = debug_code(user_id=1, source_code=code, language='cpp', compiler_error="main.cpp:4:18: error: expected ';' before 'return'")
        self.assertTrue(res['success'])
        self.assertIn('semicolon', res['problem'].lower())
        self.assertIn('cout<<"Hello";', res['corrected_code'])
        self.assertNotEqual(res['corrected_code'].strip(), code.strip())

    def test_13_python_unclosed_string(self):
        """Test Python unclosed string in print("hello world) is corrected to print("hello world")."""
        code = 'print("hello world)'
        err = '  File "test.py", line 1\n    print("hello world)\n          ^\nSyntaxError: unterminated string literal'
        res = debug_code(user_id=1, source_code=code, language='python', compiler_error=err)
        self.assertTrue(res['success'])
        self.assertIn('Missing', res['problem'])
        self.assertEqual(res['corrected_code'].strip(), 'print("hello world")')

    def test_14_python_missing_colon_indent(self):
        """Test Python missing colon and indentation in if True\\nprint("Hello") is corrected."""
        code = 'if True\nprint("Hello")'
        err = '  File "test.py", line 1\n    if True\n           ^\nSyntaxError: expected \':\''
        res = debug_code(user_id=1, source_code=code, language='python', compiler_error=err)
        self.assertTrue(res['success'])
        self.assertIn('colon', res['problem'].lower())
        self.assertEqual(res['corrected_code'].strip(), 'if True:\n    print("Hello")')

if __name__ == '__main__':
    unittest.main()


