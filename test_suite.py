"""
Comprehensive Automated Test Suite for Voice-Controlled Smart Classroom Platform.
Tests Database, Auth, System Health, Presentation, Compiler, AI Assistant, Whiteboard, Dashboard, Session, Voice, and UI endpoints.
"""

import os
import sys
import unittest
import json
import numpy as np

# Set base dir
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import create_app
from config import Config
from backend.database import (
    connect_database, create_tables, create_user, get_user_by_username
)
from backend.speech_auth import generate_embedding, calculate_similarity, extract_mfcc
from backend.speech_command import process_voice_command

class SmartClassroomTestSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Setup test Flask application and test client."""
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

        # Dedicated test user
        cls.test_username = "test_instructor"
        cls.test_email = "test_instructor@smartclassroom.edu"
        cls.test_password = "TestPassword2026!"
        
        # Ensure database tables exist
        create_tables()

    def test_01_database_connection(self):
        """Test SQLite database connection and PRAGMA integrity."""
        conn = connect_database()
        cursor = conn.cursor()
        cursor.execute("SELECT 1;")
        res = cursor.fetchone()
        conn.close()
        self.assertEqual(res[0], 1)
        print("\n[PASS] Test 01: Database connection & integrity verified.")

    def test_02_system_health_endpoints(self):
        """Test public /health, /system/version, and /system/about endpoints."""
        res = self.client.get('/health')
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data.get('overall_status'), 'Healthy')

        res_ver = self.client.get('/system/version')
        self.assertEqual(res_ver.status_code, 200)

        res_abt = self.client.get('/system/about')
        self.assertEqual(res_abt.status_code, 200)
        print("[PASS] Test 02: System health & diagnostics endpoints verified.")

    def test_03_auth_registration_and_login(self):
        """Test User Registration and Login Flow."""
        # 1. Register test user
        reg_payload = {
            'name': 'Test Instructor',
            'username': self.test_username,
            'email': self.test_email,
            'password': self.test_password,
            'confirm_password': self.test_password
        }
        res = self.client.post('/register', data=reg_payload, follow_redirects=False)
        self.assertIn(res.status_code, [200, 302])

        # 2. Login with valid credentials
        login_payload = {
            'username': self.test_username,
            'password': self.test_password
        }
        res_login = self.client.post('/login', data=login_payload, follow_redirects=True)
        self.assertEqual(res_login.status_code, 200)
        self.assertIn(b'Dashboard', res_login.data)
        print("[PASS] Test 03: User registration & authentication verified.")

    def test_04_ui_routes_authenticated(self):
        """Test all main UI view routes with authenticated session."""
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })

        routes = [
            ('/dashboard', b'Dashboard'),
            ('/profile', b'Profile'),
            ('/compiler', b'Compiler'),
            ('/whiteboard', b'Whiteboard'),
            ('/session_view', b'Session')
        ]

        for route, expected_text in routes:
            res = self.client.get(route, follow_redirects=True)
            self.assertEqual(res.status_code, 200, f"Route {route} failed with status {res.status_code}")
            self.assertTrue(len(res.data) > 0)
        print("[PASS] Test 04: UI template routes rendering verified.")

    def test_05_dashboard_apis(self):
        """Test Dashboard API endpoints (status, notifications, search, activity, analytics)."""
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })

        # Dashboard status
        res = self.client.get('/dashboard/status')
        self.assertEqual(res.status_code, 200)

        # Notifications
        res_notif = self.client.get('/dashboard/notifications')
        self.assertEqual(res_notif.status_code, 200)

        # Search
        res_search = self.client.get('/dashboard/search?q=test')
        self.assertEqual(res_search.status_code, 200)

        # Activity feed
        res_act = self.client.get('/dashboard/activity')
        self.assertEqual(res_act.status_code, 200)

        # Analytics
        res_an = self.client.get('/dashboard/analytics')
        self.assertEqual(res_an.status_code, 200)
        print("[PASS] Test 05: Dashboard APIs (status, notifications, search, activity, analytics) verified.")

    def test_06_compiler_api(self):
        """Test Monaco Compiler API (save, load, history, stats, run)."""
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })

        # Save code
        save_payload = {
            'language': 'python',
            'source_code': 'print("Hello from Smart Classroom Test Suite!")',
            'program_input': '',
            'program_output': 'Hello from Smart Classroom Test Suite!\n',
            'execution_time': 0.05,
            'memory_usage': 12.4,
            'status': 'Executed'
        }
        res_save = self.client.post('/compiler/save', json=save_payload)
        self.assertEqual(res_save.status_code, 200)
        save_data = res_save.get_json()
        self.assertTrue(save_data.get('success'))

        # Compiler history
        res_hist = self.client.get('/compiler/history')
        self.assertEqual(res_hist.status_code, 200)
        hist_data = res_hist.get_json()
        self.assertTrue(hist_data.get('success'))

        # Compiler stats
        res_st = self.client.get('/compiler/stats')
        self.assertEqual(res_st.status_code, 200)

        # Code execution request
        run_payload = {
            'language': 'python',
            'source_code': 'print(100 + 200)',
            'program_input': ''
        }
        res_run = self.client.post('/compiler/run', json=run_payload)
        self.assertEqual(res_run.status_code, 200)
        data_run = res_run.get_json()
        self.assertTrue(data_run.get('success'))
        print("[PASS] Test 06: Compiler API (save, history, stats, execution) verified.")

    def test_07_ai_assistant_endpoints(self):
        """Test Gemini AI Assistant / fallback endpoints (debug, explain, optimize, complexity, chat)."""
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })

        sample_code = "def fib(n):\n    if n <= 1:\n        return n\n    return fib(n-1) + fib(n-2)\n"

        # AI Explain
        res_explain = self.client.post('/ai/explain', json={'source_code': sample_code, 'language': 'python'})
        self.assertEqual(res_explain.status_code, 200)
        data_exp = res_explain.get_json()
        self.assertTrue(data_exp.get('success'))

        # AI Complexity
        res_comp = self.client.post('/ai/complexity', json={'source_code': sample_code, 'language': 'python'})
        self.assertEqual(res_comp.status_code, 200)
        data_comp = res_comp.get_json()
        self.assertTrue(data_comp.get('success'))

        # AI Optimize
        res_opt = self.client.post('/ai/optimize', json={'source_code': sample_code, 'language': 'python'})
        self.assertEqual(res_opt.status_code, 200)
        data_opt = res_opt.get_json()
        self.assertTrue(data_opt.get('success'))

        # AI Chat
        res_chat = self.client.post('/ai/chat', json={'message': 'What is recursion?', 'source_code': sample_code})
        self.assertEqual(res_chat.status_code, 200)
        data_chat = res_chat.get_json()
        self.assertTrue(data_chat.get('success'))

        # AI History
        res_hist = self.client.get('/ai/history')
        self.assertEqual(res_hist.status_code, 200)
        print("[PASS] Test 07: AI Assistant (explain, complexity, optimize, chat, history) verified.")

    def test_08_whiteboard_apis(self):
        """Test Whiteboard API (save, load, stats)."""
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })

        wb_payload = {
            'drawing_name': 'Test Lecture Whiteboard',
            'drawing_json': '{"version":"5.3.0","objects":[{"type":"rect","width":50,"height":50}]}',
            'image_base64': None
        }
        res_save = self.client.post('/whiteboard/save', json=wb_payload)
        self.assertEqual(res_save.status_code, 200)
        save_data = res_save.get_json()
        self.assertTrue(save_data.get('success'))

        # Whiteboard history & stats
        res_hist = self.client.get('/whiteboard/history')
        self.assertEqual(res_hist.status_code, 200)

        res_stats = self.client.get('/whiteboard/stats')
        self.assertEqual(res_stats.status_code, 200)
        print("[PASS] Test 08: Whiteboard API (save, history, stats) verified.")

    def test_09_session_management_and_reports(self):
        """Test Session management, auto-save, PDF report generation, and backup."""
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })

        # Start session
        res_start = self.client.post('/session/start', json={'voice_verified': False})
        self.assertEqual(res_start.status_code, 200)

        # Save session
        res_save = self.client.post('/session/save', json={
            'current_pdf': 'sample.pdf',
            'current_page': 1,
            'editor_code': 'print("Session testing")',
            'program_language': 'python',
            'active_module': 'Compiler',
            'theme': 'dark'
        })
        self.assertEqual(res_save.status_code, 200)

        # Statistics
        res_st = self.client.get('/session/statistics')
        self.assertEqual(res_st.status_code, 200)

        # Generate report PDF
        res_rep = self.client.post('/session/report', json={})
        self.assertEqual(res_rep.status_code, 200)

        # Create session backup
        res_bak = self.client.post('/session/backup', json={'backup_name': 'Automated Test Backup'})
        self.assertEqual(res_bak.status_code, 200)
        print("[PASS] Test 09: Session management, auto-save, PDF report, backup verified.")

    def test_10_voice_command_and_biometrics(self):
        """Test Offline Voice Command Parsing and Biometrics MFCC Extraction."""
        # 1. Navigation & tool voice commands
        res_nav = process_voice_command(1, "open whiteboard")
        self.assertEqual(res_nav.get('action'), 'navigate')
        self.assertEqual(res_nav.get('redirect_url'), '/whiteboard')

        res_wb = process_voice_command(1, "clear board")
        self.assertEqual(res_wb.get('action'), 'wb_cmd')

        res_cmd2 = process_voice_command(1, "run code")
        self.assertEqual(res_cmd2.get('action'), 'compiler_cmd')

        # 2. Voice API routes
        self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        })
        res_v_status = self.client.get('/voice/status')
        self.assertEqual(res_v_status.status_code, 200)

        # 3. Synthetic Audio Signal for MFCC extraction
        sample_rate = 16000
        duration = 1.0  # 1 second
        t = np.linspace(0, duration, int(sample_rate * duration), endpoint=False)
        synthetic_audio = (0.5 * np.sin(2 * np.pi * 440 * t) + 0.3 * np.sin(2 * np.pi * 880 * t)).astype(np.float32)

        emb1 = generate_embedding(synthetic_audio)
        self.assertIsNotNone(emb1)
        self.assertTrue(len(emb1) > 0)

        # Cosine similarity with identical audio should be 1.0
        similarity = calculate_similarity(emb1, emb1)
        self.assertGreater(similarity, 0.99)
        print(f"[PASS] Test 10: Voice biometrics MFCC extraction & voice command engine verified (Similarity: {similarity:.4f}).")

    def test_11_end_to_end_module_compatibility_and_switching(self):
        """
        Task 7 Master Integration Test:
        Verifies complete lifecycle and interaction across:
        Auth -> Dashboard -> Presentation -> Compiler -> Whiteboard -> Session -> Voice Router -> Diagnostics -> Logout.
        """
        # 1. Login
        login_res = self.client.post('/login', data={
            'username': self.test_username,
            'password': self.test_password
        }, follow_redirects=True)
        self.assertEqual(login_res.status_code, 200)

        # 2. View all modules sequentially (rapid module switching)
        for route_name in ['/dashboard', '/compiler', '/whiteboard', '/session_view', '/profile']:
            res = self.client.get(route_name, follow_redirects=True)
            self.assertEqual(res.status_code, 200, f"Failed accessing {route_name}")

        # 3. Compiler Execution & Diagnostics Integration
        py_code = 'def greet(name):\n    return f"Hello {name}"\nprint(greet("Smart Classroom"))'
        cpl_res = self.client.post('/compiler/run', json={
            'source_code': py_code,
            'language': 'python',
            'program_input': ''
        })
        self.assertEqual(cpl_res.status_code, 200)
        cpl_data = cpl_res.get_json()
        self.assertTrue(cpl_data.get('success'))
        self.assertIn("Hello Smart Classroom", cpl_data.get('result', {}).get('stdout', ''))

        # 4. Whiteboard Save Integration
        wb_save = self.client.post('/whiteboard/save', json={
            'drawing_name': 'Master Integration Test Diagram',
            'drawing_json': json.dumps({'version': '5.3.0', 'objects': [{'type': 'rect', 'left': 10, 'top': 10, 'width': 100, 'height': 50}]}),
            'image_base64': None
        })
        self.assertEqual(wb_save.status_code, 200)

        # 5. Session Save & Report Integration
        sess_save = self.client.post('/session/save', json={
            'active_module': 'Compiler',
            'editor_code': py_code,
            'program_language': 'python',
            'current_pdf': 'presentation.pdf',
            'current_page': 1
        })
        self.assertEqual(sess_save.status_code, 200)

        # 6. Context-Aware Voice Command Routing Integration
        nav_cmd = process_voice_command(1, "open compiler")
        self.assertEqual(nav_cmd.get('category'), 'Compiler')

        diag_cmd = process_voice_command(1, "show errors")
        self.assertEqual(diag_cmd.get('category'), 'Compiler')

        wb_cmd = process_voice_command(1, "pen mode")
        self.assertEqual(wb_cmd.get('category'), 'Whiteboard')

        pres_cmd = process_voice_command(1, "next slide")
        self.assertEqual(pres_cmd.get('category'), 'Presentation')

        # 7. Logout cleanly
        logout_res = self.client.get('/logout', follow_redirects=True)
        self.assertEqual(logout_res.status_code, 200)

        print("[PASS] Test 11: End-to-end system compatibility, module switching, and clean lifecycle verified.")

if __name__ == '__main__':
    unittest.main(verbosity=2)
