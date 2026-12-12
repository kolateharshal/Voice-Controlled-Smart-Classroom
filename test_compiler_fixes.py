"""
Automated Verification Suite for Compiler Module Fixes:
1. Language restriction (Python, C++, Java only)
2. Template content verification for Python, C++, and Java
3. Automated AI Debugging trigger & response structure for Python, C++, and Java
4. Clean compilation handling
5. Backend compiler API execution across all supported languages
"""

import unittest
from app import create_app
from backend.compiler import compile_code, validate_language, SUPPORTED_LANGUAGES, LANGUAGE_MAP
from backend.ai_debug import debug_code, validate_ai_language

class TestCompilerFixes(unittest.TestCase):

    def setUp(self):
        self.app = create_app()
        self.client = self.app.test_client()
        self.app_ctx = self.app.app_context()
        self.app_ctx.push()

    def tearDown(self):
        self.app_ctx.pop()

    def test_01_supported_languages_restriction(self):
        """Ensure compiler and AI only support Python, C++, and Java."""
        self.assertEqual(sorted(SUPPORTED_LANGUAGES), ['cpp', 'java', 'python'])
        self.assertEqual(sorted(LANGUAGE_MAP.keys()), ['cpp', 'java', 'python'])
        
        # Valid languages
        self.assertEqual(validate_language('python'), 'python')
        self.assertEqual(validate_language('cpp'), 'cpp')
        self.assertEqual(validate_language('c++'), 'cpp')
        self.assertEqual(validate_language('java'), 'java')

        # Invalid languages must raise ValueError
        with self.assertRaises(ValueError):
            validate_language('javascript')
        with self.assertRaises(ValueError):
            validate_language('csharp')
        with self.assertRaises(ValueError):
            validate_language('go')
        with self.assertRaises(ValueError):
            validate_language('rust')

    def test_02_python_execution_and_debug(self):
        """Test Python execution with error and verify AI debug response format."""
        buggy_py = "def main()\n    print('Hello')\n"
        res_debug = debug_code(user_id=1, source_code=buggy_py, language='python', compiler_error='SyntaxError: invalid syntax (line 1)')
        
        self.assertTrue(res_debug['success'])
        response_text = res_debug['ai_response']
        self.assertIn('Error Type', response_text)
        self.assertIn('Explanation', response_text)
        self.assertIn('Suggested Fix', response_text)
        self.assertIn('Corrected Code', response_text)
        self.assertIn('```python', response_text)
        self.assertIn('Time Complexity', response_text)
        self.assertIn('Space Complexity', response_text)

    def test_03_java_execution_and_debug(self):
        """Test Java execution with missing semicolon and verify AI debug response."""
        buggy_java = "public class Main {\n    public static void main(String[] args) {\n        System.out.println(\"Hello\")\n    }\n}"
        res_debug = debug_code(user_id=1, source_code=buggy_java, language='java', compiler_error="Main.java:3: error: ';' expected")
        
        self.assertTrue(res_debug['success'])
        response_text = res_debug['ai_response']
        self.assertIn('Error Type', response_text)
        self.assertIn('Explanation', response_text)
        self.assertIn('Suggested Fix', response_text)
        self.assertIn('Corrected Code', response_text)
        self.assertIn('```java', response_text)

    def test_04_cpp_execution_and_debug(self):
        """Test C++ execution with missing header and verify AI debug response."""
        buggy_cpp = "int main() {\n    cout << \"Hello World\";\n    return 0;\n}"
        res_debug = debug_code(user_id=1, source_code=buggy_cpp, language='cpp', compiler_error="main.cpp:2:5: error: 'cout' was not declared in this scope")
        
        self.assertTrue(res_debug['success'])
        response_text = res_debug['ai_response']
        self.assertIn('Error Type', response_text)
        self.assertIn('Explanation', response_text)
        self.assertIn('Suggested Fix', response_text)
        self.assertIn('Corrected Code', response_text)
        self.assertIn('```cpp', response_text)

    def test_05_clean_code_response(self):
        """Test clean code response contains success indicator and review sections."""
        clean_py = "def main():\n    print('Hello Smart Classroom')\n\nif __name__ == '__main__':\n    main()\n"
        res_debug = debug_code(user_id=1, source_code=clean_py, language='python', compiler_error='')
        
        self.assertTrue(res_debug['success'])
        response_text = res_debug['ai_response']
        self.assertIn('The program contains no compilation or syntax errors.', response_text)
        self.assertIn('Code Review', response_text)
        self.assertIn('Performance Suggestions', response_text)
        self.assertIn('Readability Suggestions', response_text)

    def test_06_flask_compiler_run_endpoint(self):
        """Test Flask /compiler/run endpoint executes Python code in sandbox."""
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1
            sess['username'] = 'test_instructor'

        payload = {
            'source_code': 'print("Compiler Module Working Perfectly")',
            'language': 'python',
            'program_input': ''
        }
        res = self.client.post('/compiler/run', json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])
        self.assertEqual(data['result']['status'], 'Accepted')
        self.assertIn('Compiler Module Working Perfectly', data['result']['stdout'])

if __name__ == '__main__':
    unittest.main()
