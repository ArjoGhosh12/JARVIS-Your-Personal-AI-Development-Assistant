
import requests


class JarvisAssistant:

    def __init__(self):

        self.base_url = "http://127.0.0.1:8765"

        self.session = requests.Session()

    def ask(self, command):

        try:

            response = self.session.post(

                f"{self.base_url}/chat",

                json={
                    "text": command
                },

                timeout=120

            )

            response.raise_for_status()

            return response.json()

        except requests.ConnectionError:

            return {
                "reply": (
                    "Sir, the Jarvis backend "
                    "is currently offline."
                )
            }

        except Exception as error:

            return {
                "reply": f"An error occurred: {error}"
            }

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
                "reply": f"Execution failed: {error}"
            }

    def reject(self, confirmation_id):

        response = self.session.post(
            "http://127.0.0.1:8765/reject",
            json={
                "id": confirmation_id
            },
            timeout=10
        )

        response.raise_for_status()

        return response.json()

if __name__ == "__main__":

    assistant = JarvisAssistant()

    while True:

        command = input("YOU: ")

        if command.lower() == "exit":
            break

        response = assistant.ask(command)

        print("JARVIS:", response)
