from dotenv import load_dotenv
load_dotenv()
import claude_client

result = claude_client.generate_sql("What was our total net revenue?")
print(result)
