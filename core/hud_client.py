
import requests


class HUDClient:

    def __init__(self):

        self.url = (
            "http://127.0.0.1:8765/hud/update"
        )

    def send(self, payload):

        try:

            response = requests.post(
                self.url,
                json=payload,
                timeout=1
            )

            response.raise_for_status()

        except requests.RequestException as error:

            print(f"[HUD] {error}")

    def status(self, state, message=""):

        self.send({
            "status": state,
            "message": message
        })

    def user(self, text):

        self.send({
            "role": "user",
            "text": text
        })

    def assistant(self, text):

        self.send({
            "role": "assistant",
            "text": text
        })

    def log(self, message):

        self.send({
            "log": message
        })


hud = HUDClient()
