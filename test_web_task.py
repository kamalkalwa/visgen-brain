"""
Test script to exercise the WebBrowser agent tool.
Verifies: parse robustness, ANSWER routing, DuckDuckGo search.
"""
import asyncio
import os
import sys
import dotenv

dotenv.load_dotenv()

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


async def test_web_browser_task():
    """Test the WebBrowser tool with a simple search task."""
    from tools.web_browser import WebBrowser

    browser = WebBrowser()
    try:
        print("=" * 60)
        print("VisGen AI Brain - Web Browser Agent Test")
        print("=" * 60)
        print("\nTask: Search for 'What is the capital of France'")
        print("      and return the answer.\n")

        result = await browser.execute(
            tool="web_browser",
            action="execute",
            description="Search for 'What is the capital of France' and return the answer",
            parameters={"query": "What is the capital of France"},
        )

        print("\n" + "=" * 60)
        print("RESULT:")
        print("=" * 60)
        print(result)
        return result

    except Exception as e:
        print(f"\nError during execution: {e}")
        import traceback
        traceback.print_exc()
    finally:
        await browser.cleanup()
        print("\nBrowser cleaned up.")


def test_parse_robustness():
    """Unit test for the improved parse function."""
    from tools.web_browser import parse

    # Standard format (should always work)
    result = parse("Thought: Testing\nAction: Click [5]")
    assert result == {"action": "Click", "args": ["5"]}, f"Standard Click failed: {result}"

    result = parse("Thought: Typing\nAction: Type [9]; [hello world]")
    assert result == {"action": "Type", "args": ["9", "hello world"]}, f"Standard Type failed: {result}"

    result = parse("Thought: Done\nAction: ANSWER; [Paris]")
    assert result == {"action": "ANSWER", "args": ["Paris"]}, f"Standard ANSWER failed: {result}"

    # Missing "Action:" prefix (the main issue from test run)
    result = parse("Thought: I see the answer\nANSWER; Paris")
    assert result["action"] == "ANSWER", f"Fallback ANSWER failed: {result}"

    result = parse("Thought: Need to scroll\nScroll WINDOW; down")
    assert result["action"] == "Scroll", f"Fallback Scroll failed: {result}"

    # Action with trailing semicolon should be stripped
    result = parse("Thought: Done\nAction: ANSWER; Paris")
    assert result["action"] == "ANSWER", f"Semicolon strip failed: {result}"

    # Simple actions
    result = parse("Thought: Wait for page\nAction: Wait")
    assert result == {"action": "Wait", "args": None}, f"Wait failed: {result}"

    result = parse("Thought: Go back\nAction: GoBack")
    assert result == {"action": "GoBack", "args": None}, f"GoBack failed: {result}"

    print("All parse tests passed!")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--parse-only":
        test_parse_robustness()
    else:
        test_parse_robustness()
        print()
        asyncio.run(test_web_browser_task())
