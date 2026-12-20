import unittest

from backend.conversation.reply_text import clean_reply


class ReplyTextTests(unittest.TestCase):
    def test_removes_stage_directions_and_escaped_markdown(self):
        self.assertEqual(clean_reply(r"– \_wzdycha\_ – Od trzech dni.\n\nTrochę mnie boli."),
                         "Od trzech dni. Trochę mnie boli.")
        self.assertEqual(clean_reply("– **zaczynam powoli** – Od wczoraj."), "Od wczoraj.")
        self.assertEqual(clean_reply("_(westchnienie)_"), "")
        self.assertEqual(clean_reply("**Od rana** boli mnie głowa."), "Od rana boli mnie głowa.")

    def test_preserves_normal_parentheses(self):
        self.assertEqual(clean_reply("Od wtorku (chyba od rana)."), "Od wtorku (chyba od rana).")
