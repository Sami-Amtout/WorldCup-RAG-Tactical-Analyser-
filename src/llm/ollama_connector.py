from ollama import chat

MODEL_NAME = "llama3.1:8b"


def generate_response(prompt: str) -> str:
    """
    Send the prompt to the local Ollama model.
    """

    response = chat(
        model=MODEL_NAME,
        messages=[
            {
                "role": "user",
                "content": prompt,
            }
        ],
    )

    return response["message"]["content"]