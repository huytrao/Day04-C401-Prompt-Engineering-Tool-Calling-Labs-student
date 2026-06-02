#!/usr/bin/env python3
"""
Auto-run 3 turns for chat.py to generate transcripts.
Feeds 3 sample queries without waiting for user input.
"""
import subprocess
import sys
import time

# 3 sample turns to feed
TURNS = [
    "What are the latest tweets about AI regulation from OpenAI?",
    "Actually, I want to search for news about GPT-5. Can you find recent articles?",
    "Send a summary to my Telegram channel",
]

def run_chat_with_inputs():
    """Run chat.py and send inputs."""
    cmd = [sys.executable, "chat.py", "--provider", "openrouter", "--version", "v3"]
    
    print(f"[*] Starting chat.py with command: {' '.join(cmd)}")
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, 
                           stderr=subprocess.STDOUT, text=True)
    
    for i, turn in enumerate(TURNS, 1):
        print(f"\n[Turn {i}] Sending: {turn}")
        proc.stdin.write(turn + "\n")
        proc.stdin.flush()
        time.sleep(2)  # Give agent time to process
    
    # Send exit command
    print("\n[Exit] Sending 'exit' to finish")
    proc.stdin.write("exit\n")
    proc.stdin.flush()
    
    # Wait for completion
    stdout, _ = proc.communicate(timeout=30)
    print(stdout)

if __name__ == "__main__":
    try:
        run_chat_with_inputs()
        print("\n[OK] Chat transcript saved.")
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)
