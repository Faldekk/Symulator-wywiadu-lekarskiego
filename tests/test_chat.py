import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

from backend.main import app


class ChatTests(unittest.TestCase):
    def test_chat_returns_patient_reply_and_bounded_trust(self):
        case_id = str(app.case_catalog()["cases"][0])
        patient_turn = Mock(reply=" Odpowiedź pacjenta. ", ready_for_plan=False, revealed={})
        patient_turn.communication.model_dump.return_value = {
            "respectful": True,
            "relevant": True,
            "acknowledges_concern": True,
        }

        with patch.object(app.patient, "reply", return_value=patient_turn) as reply:
            response = app.chat(app.ChatMessage(text="  Co Panu dolega? ", trust=95), case_id)

        self.assertEqual(response["reply"], "Odpowiedź pacjenta.")
        self.assertEqual(response["trust"], 100)
        self.assertEqual(reply.call_args.args[0][-1]["content"], "Co Panu dolega?")

    def test_chat_returns_service_unavailable_when_model_is_down(self):
        case_id = str(app.case_catalog()["cases"][0])
        with patch.object(app.patient, "reply", side_effect=OSError("offline")):
            with self.assertRaises(HTTPException) as error:
                app.chat(app.ChatMessage(text="Co Panu dolega?"), case_id)

        self.assertEqual(error.exception.status_code, 503)
