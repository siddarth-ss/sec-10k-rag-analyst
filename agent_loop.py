import anthropic
from dotenv import load_dotenv
from answer import MODEL
from search import Searcher

load_dotenv()
client = anthropic.Anthropic()
searcher = Searcher()

# 1. Describe the tool to Claude (name, description, input format)
TOOLS = [{
    "name": "search_filings",
    "description": "Search SEC 10-K filings for AAPL, MSFT, NVDA, JPM, WMT. Returns the top passages with chunk IDs.",
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "What to search for, without the company name"},
            "ticker": {"type": "string", "description": "One of AAPL, MSFT, NVDA, JPM, WMT"},
        },
        "required": ["query"],
    },
}]

def search_filings(query, ticker=None):  
    results = searcher.hybrid_search(query, k=5, ticker=ticker.upper() if ticker else None)
    return "\n\n".join(f"[{chunk['chunk_id']}] {chunk['text']}" for chunk, score in results)
    ...

def run(question, max_steps=5):
    messages = [{"role": "user", "content": question}]
    for step in range(max_steps):
        response = client.messages.create(
            model=MODEL, max_tokens=2000, tools=TOOLS, messages=messages,
            system="Answer only from search results. Cite chunk IDs. If the results don't contain the answer, say you don't know.",
        )
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason != "tool_use":                      # done
            return "".join(block.text for block in response.content if block.type == "text")

        tool_results = []                                            # collect ALL tool results
        for block in response.content:
            if block.type == "tool_use":
                print(f"Step {step + 1}: Claude called {block.name} with {block.input}")
                result = search_filings(**block.input)
                tool_results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})
        messages.append({"role": "user", "content": tool_results})   # ONE message, a real list
    return "Stopped: too many steps."

if __name__ == "__main__":
    print(run("Compare Apple's and Microsoft's R&D spending."))
    print("\n" + "=" * 60 + "\n")
    print(run("What will NVIDIA's revenue be in 2030?"))