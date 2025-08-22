import unittest
from unittest.mock import patch, MagicMock
import os

# python

from main import (
    create_servicenow_ticket,
    send_email_generic,
    send_email_reply,
    send_email_reply_from_string,
    get_incident_status,
    notify_on_close,
    check_status_and_notify_from_string,
)

class TestMain(unittest.TestCase):
    @patch.dict(os.environ, {"DRY_RUN": "true"})
    def test_create_servicenow_ticket_dry_run(self):
        ticket = create_servicenow_ticket("Test issue")
        self.assertTrue(ticket.startswith("INC") and len(ticket) > 3)

    @patch.dict(os.environ, {"DRY_RUN": "false"})
    def test_create_servicenow_ticket_missing_config(self):
        with self.assertRaises(ValueError):
            create_servicenow_ticket("Test issue")

    @patch.dict(os.environ, {
        "DRY_RUN": "false",
        "SERVICENOW_INSTANCE": "http://fake",
        "SERVICENOW_USER": "user",
        "SERVICENOW_PASS": "pass"
    })
    @patch("main.requests.post")
    def test_create_servicenow_ticket_real(self, mock_post):
        mock_post.return_value.status_code = 201
        mock_post.return_value.json.return_value = {"result": {"number": "INC1234567"}}
        ticket = create_servicenow_ticket("Test issue")
        self.assertEqual(ticket, "INC1234567")

    @patch.dict(os.environ, {"DRY_RUN": "true"})
    def test_send_email_generic_dry_run(self):
        result = send_email_generic("a@b.com", "sub", "body")
        self.assertIn("[DRY-RUN]", result)

    @patch.dict(os.environ, {"DRY_RUN": "false"})
    def test_send_email_generic_missing_config(self):
        with self.assertRaises(ValueError):
            send_email_generic("a@b.com", "sub", "body")

    @patch.dict(os.environ, {
        "DRY_RUN": "false",
        "FROM_EMAIL": "from@a.com",
        "EMAIL_PASS": "pass",
        "SMTP_HOST": "smtp.test.com",
        "SMTP_PORT": "587"
    })
    @patch("main.smtplib.SMTP")
    def test_send_email_generic_real(self, mock_smtp):
        mock_server = MagicMock()
        mock_smtp.return_value.__enter__.return_value = mock_server
        result = send_email_generic("a@b.com", "sub", "body")
        self.assertIn("Email sent to", result)
        mock_server.sendmail.assert_called()

    @patch("main.send_email_generic")
    def test_send_email_reply(self, mock_send):
        mock_send.return_value = "sent"
        result = send_email_reply("a@b.com", "INC123")
        self.assertEqual(result, "sent")
        mock_send.assert_called_with("a@b.com", "Ticket Confirmation: INC123", "✅ Your ServiceNow ticket has been raised: INC123")

    @patch("main.send_email_reply")
    def test_send_email_reply_from_string(self, mock_reply):
        mock_reply.return_value = "sent"
        result = send_email_reply_from_string("to=a@b.com;ticket_id=INC123")
        self.assertEqual(result, "sent")
        result_err = send_email_reply_from_string("badinput")
        self.assertIn("Error parsing input", result_err)

    @patch.dict(os.environ, {"DRY_RUN": "true"})
    def test_get_incident_status_dry_run(self):
        status = get_incident_status("INC123")
        self.assertEqual(status["state"], "7")
        self.assertEqual(status["state_label"], "Closed")

    @patch.dict(os.environ, {"DRY_RUN": "false"})
    def test_get_incident_status_missing_config(self):
        with self.assertRaises(ValueError):
            get_incident_status("INC123")

    @patch.dict(os.environ, {
        "DRY_RUN": "false",
        "SERVICENOW_INSTANCE": "http://fake",
        "SERVICENOW_USER": "user",
        "SERVICENOW_PASS": "pass"
    })
    @patch("main.requests.get")
    def test_get_incident_status_real(self, mock_get):
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {"result": [{"number": "INC123", "state": "6"}]}
        status = get_incident_status("INC123")
        self.assertEqual(status["state"], "6")
        self.assertEqual(status["state_label"], "Resolved")

    @patch("main.get_incident_status")
    @patch("main.send_email_generic")
    def test_notify_on_close_closed(self, mock_send, mock_status):
        mock_status.return_value = {"state": "7", "state_label": "Closed", "number": "INC123"}
        result = notify_on_close("a@b.com", "INC123")
        self.assertIn("Notified closure", result)
        self.assertEqual(mock_send.call_count, 2)

    @patch("main.get_incident_status")
    @patch("main.send_email_generic")
    def test_notify_on_close_not_closed(self, mock_send, mock_status):
        mock_status.return_value = {"state": "2", "state_label": "In Progress", "number": "INC123"}
        result = notify_on_close("a@b.com", "INC123")
        self.assertIn("not closed", result)
        mock_send.assert_not_called()

    @patch("main.notify_on_close")
    def test_check_status_and_notify_from_string(self, mock_notify):
        mock_notify.return_value = "done"
        result = check_status_and_notify_from_string("to=a@b.com;ticket_id=INC123")
        self.assertEqual(result, "done")
        result_err = check_status_and_notify_from_string("badinput")
        self.assertIn("Error parsing input", result_err)

if __name__ == "__main__":
    unittest.main()