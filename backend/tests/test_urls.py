"""Test what the midiworld URLs actually return."""
import requests

urls = [
    "https://www.midiworld.com/files/1148.mid",
    "https://www.midiworld.com/files/1025.mid",
    "https://www.midiworld.com/files/1352.mid",
]

for url in urls:
    print(f"\n--- {url} ---")
    try:
        r = requests.get(url, timeout=10)
        print(f"Status: {r.status_code}")
        print(f"Content-Type: {r.headers.get('Content-Type', 'N/A')}")
        print(f"Size: {len(r.content)} bytes")
        if len(r.content) >= 4:
            print(f"First 4 bytes: {r.content[:4]}")
        if len(r.content) < 500:
            print(f"Content: {r.content[:200]}")
        else:
            # Check if it's HTML or MIDI
            try:
                text = r.content[:200].decode('utf-8', errors='replace')
                if '<' in text[:50]:
                    print("Looks like HTML")
                elif r.content[:4] == b'MThd':
                    print("Looks like valid MIDI")
                else:
                    print(f"Unknown format preview: {text[:100]}")
            except Exception as e:
                print(f"Decode error: {e}")
    except Exception as e:
        print(f"Error: {e}")
