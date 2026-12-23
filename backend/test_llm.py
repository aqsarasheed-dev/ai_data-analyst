from llm import chat_json

result = chat_json(
    system="Tum ek helpful assistant ho. Sirf JSON do.",
    user='2 + 2 kitna hota hai? Format: {"answer": <number>}',
)
print("LLM ka jawab:", result)