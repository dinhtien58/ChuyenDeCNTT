"""Gemini error and connection lifecycle regression checks (offline)."""
import unittest
from unittest.mock import patch, MagicMock

from src.rag import generate_answer, describe_gemini_error


class RagTests(unittest.TestCase):
    def test_socket_error_is_detected_through_wrapper(self):
        socket_error = OSError(10013, 'socket access denied')
        wrapped = RuntimeError('transport failure')
        wrapped.__cause__ = socket_error
        self.assertIn('10013', describe_gemini_error(wrapped))

    def test_api_error_does_not_echo_credentials(self):
        exc = RuntimeError('request URL contains secret-key')
        exc.code = 404
        message = describe_gemini_error(exc)
        self.assertIn('404', message)
        self.assertNotIn('secret-key', message)

    def test_client_is_closed_on_success_and_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail), patch('google.genai.Client') as factory:
                client = MagicMock()
                factory.return_value.__enter__.return_value = client
                if fail:
                    client.models.generate_content.side_effect = RuntimeError('failed')
                    with self.assertRaises(RuntimeError):
                        generate_answer('question', 'context', api_key='test')
                else:
                    client.models.generate_content.return_value.text = 'answer'
                    self.assertEqual(generate_answer('question', 'context', api_key='test'), 'answer')
                factory.return_value.__exit__.assert_called_once()
                self.assertEqual(factory.call_args.kwargs['http_options'].timeout, 60000)


if __name__ == '__main__':
    unittest.main()
