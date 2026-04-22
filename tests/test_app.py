import unittest
from app import app, db, User, MaintenanceRequest


class PamsAppTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.ctx = app.app_context()
        self.ctx.push()

    def tearDown(self):
        db.session.remove()
        self.ctx.pop()

    def login(self, email, password='123'):
        return self.client.post('/login', data={'email': email, 'password': password}, follow_redirects=True)

    def test_seeded_admin_login(self):
        response = self.login('admin1@test.com')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Welcome', response.data)

    def test_tenant_can_submit_maintenance_request(self):
        self.login('will@test.com')
        tenant_user = User.query.filter_by(email='will@test.com').first()
        before_count = MaintenanceRequest.query.filter_by(tenant_id=tenant_user.tenant_id).count()
        response = self.client.post(
            '/maintenance',
            data={
                'issue_title': 'Broken light',
                'apartment_id': tenant_user.tenant.leases[0].apartment_id,
                'priority': 'LOW',
                'description': 'The hallway light is not working and needs repair.'
            },
            follow_redirects=True,
        )
        after_count = MaintenanceRequest.query.filter_by(tenant_id=tenant_user.tenant_id).count()
        self.assertEqual(response.status_code, 200)
        self.assertGreater(after_count, before_count)
        self.assertIn(b'Maintenance request submitted successfully', response.data)


if __name__ == '__main__':
    unittest.main()
