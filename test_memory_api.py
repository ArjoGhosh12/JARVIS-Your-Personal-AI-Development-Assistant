
import os
import unittest

from unittest.mock import patch

from fastapi import HTTPException, Request

from core.memory.memory_auth import (
    verify_memory_access
)


TEST_KEY = "test-key-" + ("x" * 48)


def make_request(host="127.0.0.1"):

    return Request({
        "type": "http",
        "client": (host, 50000),
        "headers": []
    })


class TestMemoryAuthentication(unittest.TestCase):

    def test_valid_key(self):

        with patch.dict(
            os.environ,
            {"JARVIS_MEMORY_KEY": TEST_KEY}
        ):

            self.assertTrue(
                verify_memory_access(
                    make_request(),
                    TEST_KEY
                )
            )

    def test_missing_key(self):

        with patch.dict(
            os.environ,
            {"JARVIS_MEMORY_KEY": TEST_KEY}
        ):

            with self.assertRaises(HTTPException) as error:

                verify_memory_access(
                    make_request(),
                    None
                )

            self.assertEqual(
                error.exception.status_code,
                401
            )

    def test_invalid_key(self):

        with patch.dict(
            os.environ,
            {"JARVIS_MEMORY_KEY": TEST_KEY}
        ):

            with self.assertRaises(HTTPException) as error:

                verify_memory_access(
                    make_request(),
                    "wrong-key"
                )

            self.assertEqual(
                error.exception.status_code,
                401
            )

    def test_remote_access(self):

        with patch.dict(
            os.environ,
            {"JARVIS_MEMORY_KEY": TEST_KEY}
        ):

            with self.assertRaises(HTTPException) as error:

                verify_memory_access(
                    make_request("192.168.1.100"),
                    TEST_KEY
                )

            self.assertEqual(
                error.exception.status_code,
                403
            )

    def test_missing_configuration(self):

        with patch.dict(
            os.environ,
            {"JARVIS_MEMORY_KEY": ""}
        ):

            with self.assertRaises(HTTPException) as error:

                verify_memory_access(
                    make_request(),
                    TEST_KEY
                )

            self.assertEqual(
                error.exception.status_code,
                503
            )


if __name__ == "__main__":

    unittest.main(verbosity=2)
