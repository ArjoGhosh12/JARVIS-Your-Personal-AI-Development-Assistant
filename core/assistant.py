
from core import identity as brand
import os
from pathlib import Path

import requests
from dotenv import dotenv_values


class OrionAssistant:

    def __init__(self):

        self.base_url = "http://127.0.0.1:8765"

        self.session = requests.Session()
        self.session.trust_env = False
        self.voice = False
        self.session_id = "desktop"
        self.memory_key = os.getenv("ORION_MEMORY_KEY") or dotenv_values(
            Path(__file__).resolve().parents[1] / ".env").get("ORION_MEMORY_KEY")

    def ask(self, command, *, context=None):

        try:

            response = self.session.post(

                f"{self.base_url}/chat",
                headers={**({"X-Memory-Key": self.memory_key} if self.memory_key else {}),
                         **({"X-Orion-Voice": "1"} if self.voice else {})},
                allow_redirects=False,

                json={
                    "text": command,
                    **({"session_id": self.session_id} if self.memory_key else {}),
                    **({"voice_context": context} if self.voice and context else {})
                },

                timeout=120

            )

            response.raise_for_status()

            return response.json()

        except requests.ConnectionError:

            return {
                "reply": (
                    f"Sir, the {brand.NAME} backend "
                    "is currently offline."
                )
            }

        except Exception as error:

            return {
                "reply": "The backend request failed. Check the connection and local access settings."
            }

    def local_turn(self,command,reply):
        if self.memory_key:
            try:
                response = self.session.post(self.base_url+"/api/voice/local-turn",timeout=1,allow_redirects=False,
                    headers={"X-Memory-Key":self.memory_key},json={"session_id":self.session_id,
                                                                    "text":command[:800],"answer":reply[:1800]})
                return response.json().get("request_id")
            except (ValueError,requests.RequestException):
                pass

    def interrupted(self,request_id):
        if request_id and self.memory_key:
            try:
                self.session.post(self.base_url+"/api/voice/interrupted",timeout=1,allow_redirects=False,
                                  headers={"X-Memory-Key":self.memory_key},
                                  json={"session_id":self.session_id,"request_id":request_id})
            except requests.RequestException:
                pass

    def confirm(self, confirmation_id):

        try:

            response = self.session.post(

                f"{self.base_url}/confirm",

                json={
                    "id": confirmation_id
                },

                timeout=120

            )

            response.raise_for_status()

            return response.json()

        except Exception as error:

            return {
                "reply": "I could not verify the result. Check the dashboard before repeating the operation."
            }

    def reject(self, confirmation_id):

        response = self.session.post(
            f"{self.base_url}/reject",
            json={
                "id": confirmation_id
            },
            timeout=10
        )

        response.raise_for_status()

        return response.json()

if __name__ == "__main__":

    assistant = OrionAssistant()

    while True:

        command = input("YOU: ")

        if command.lower() == "exit":
            break

        response = assistant.ask(command)

        print(brand.NAME+":", response)
