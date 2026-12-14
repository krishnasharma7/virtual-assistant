"""Spotify Web API calls used by the assistant.

Credentials come from .env: CLIENT_ID, CLIENT_SECRET and REFRESH_TOKEN
(run scripts/get_refresh_token.py once to get a refresh token).
Playback control needs Spotify Premium and an active device.
"""

import base64
import json
import os

from dotenv import find_dotenv, load_dotenv
from requests import get, post, put

load_dotenv(find_dotenv())

client_id = os.getenv("CLIENT_ID")
client_secret = os.getenv("CLIENT_SECRET")


def _basic_auth_header(client_id, client_secret):
    auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    return {
        "Authorization": "Basic " + auth,
        "Content-Type": "application/x-www-form-urlencoded",
    }


def get_token():
    """App-only token (client credentials). Works for search, not for playback control."""
    url = "https://accounts.spotify.com/api/token"
    data = {"grant_type": "client_credentials"}
    result = post(url, headers=_basic_auth_header(client_id, client_secret), data=data)
    return result.json()["access_token"]


def refresh_token(client_id, client_secret):
    """User access token from the refresh token in .env (needed for playback control)."""
    url = "https://accounts.spotify.com/api/token"
    data = {"grant_type": "refresh_token", "refresh_token": os.getenv("REFRESH_TOKEN")}
    response = post(url, headers=_basic_auth_header(client_id, client_secret), data=data)
    if response.status_code == 200:
        return response.json()["access_token"]
    print("Failed to refresh token:", response.status_code)
    return None


def get_auth_header(token):
    return {"Authorization": "Bearer " + token}


# ---------- Search ----------

def search_for_artist(token, artist_name):
    url = "https://api.spotify.com/v1/search"
    query_url = url + f"?q={artist_name}&type=artist&limit=1"
    result = get(query_url, headers=get_auth_header(token))
    items = json.loads(result.content)["artists"]["items"]
    if len(items) == 0:
        print("Artist not found.")
        return None
    return items[0]


def search_for_track(token, track_name):
    url = "https://api.spotify.com/v1/search"
    query_url = url + f"?q={track_name}&type=track&limit=1"
    result = get(query_url, headers=get_auth_header(token))
    items = json.loads(result.content)["tracks"]["items"]
    if len(items) == 0:
        print("Song not found.")
        return None
    return items[0]


def get_device_id(token):
    url = "https://api.spotify.com/v1/me/player/devices"
    result = get(url, headers=get_auth_header(token))
    return json.loads(result.content)


def get_songs_by_artist(token, artist_id):
    url = f"https://api.spotify.com/v1/artists/{artist_id}/top-tracks?country=US"
    result = get(url, headers=get_auth_header(token))
    return json.loads(result.content)["tracks"]


# ---------- Parsing "play <song> by <artist>" ----------

def _letters_only(text):
    """Lowercase and keep only a-z, so 'Tyler, The Creator' and 'tyler the creator' compare equal."""
    return "".join(ch for ch in text.lower() if "a" <= ch <= "z")


def get_song_from_user(command):
    """'play shape of you by ed sheeran' -> 'shape of you'."""
    words = command.lower().split()
    start = words.index("play") + 1 if "play" in words else 0
    end = words.index("by") if "by" in words[start:] else len(words)
    return " ".join(words[start:end])


def get_artist_from_user(command):
    """'play shape of you by ed sheeran' -> 'edsheeran' (None if no artist given)."""
    words = command.lower().split()
    if "by" not in words:
        return None
    return _letters_only("".join(words[words.index("by") + 1:]))


# ---------- Playback ----------

def play_song(token, command):
    """Search for the song in the command and play it, matching the artist if one was given."""
    song = get_song_from_user(command)
    if not song:
        print("Tell me what to play, e.g. 'play shape of you by ed sheeran'.")
        return

    url = "https://api.spotify.com/v1/search"
    query_url = url + f"?q={song}&type=track&limit=50"
    result = get(query_url, headers=get_auth_header(token))
    tracks = result.json()["tracks"]["items"]

    artist = get_artist_from_user(command)
    track = None
    for candidate in tracks:
        if artist is None or _letters_only(candidate["album"]["artists"][0]["name"]) == artist:
            track = candidate
            break

    if track is None:
        print("Track not found")
        return

    url = "https://api.spotify.com/v1/me/player/play"
    data = {"uris": [track["uri"]]}
    result = put(url, data=json.dumps(data), headers=get_auth_header(token))
    print(f"Playing {track['name']} by {track['artists'][0]['name']} ({result.status_code})")


def play_song_old(token, name):
    """Earlier version: play the top search result for `name`."""
    url = "https://api.spotify.com/v1/me/player/play"
    track = search_for_track(token, name)
    if track is None:
        return
    data = {"uris": [track["uri"]]}
    result = put(url, data=json.dumps(data), headers=get_auth_header(token))
    print(result.status_code)


def skip_song(token):
    url = "https://api.spotify.com/v1/me/player/next"
    response = post(url, headers=get_auth_header(token))
    print(response.status_code)


def seek_song(token):
    """Go back to the previous track."""
    url = "https://api.spotify.com/v1/me/player/previous"
    response = post(url, headers=get_auth_header(token))
    print(response.status_code)


def get_playback_state(token):
    """Current playback state, or None if no device is active."""
    url = "https://api.spotify.com/v1/me/player"
    response = get(url, headers=get_auth_header(token))
    if response.status_code == 204 or not response.content:
        print("No active Spotify device. Start playing on a device first.")
        return None
    return response.json()


def set_volume(token, value):
    url = "https://api.spotify.com/v1/me/player/volume"
    response = put(url + f"?volume_percent={value}", headers=get_auth_header(token))
    print(response.status_code)


def volume_up_down(token, command):
    """Change the volume by 10 points, staying within 0-100."""
    state = get_playback_state(token)
    if state is None:
        return
    volume = int(state["device"]["volume_percent"])
    if command.lower() == "up":
        volume += 10
    elif command.lower() == "down":
        volume -= 10
    set_volume(token, max(0, min(100, volume)))


def toggle_shuffle(token):
    state = get_playback_state(token)
    if state is None:
        return
    new_state = str(not state["shuffle_state"]).lower()
    url = "https://api.spotify.com/v1/me/player/shuffle"
    response = put(url + f"?state={new_state}", headers=get_auth_header(token))
    print(f"Shuffle {'on' if new_state == 'true' else 'off'} ({response.status_code})")


def repeat_track(token):
    url = "https://api.spotify.com/v1/me/player/repeat?state=track"
    response = put(url, headers=get_auth_header(token))
    print(response.status_code)


def pause(token):
    url = "https://api.spotify.com/v1/me/player/pause"
    response = put(url, headers=get_auth_header(token))
    print(response.status_code)


def resume(token):
    url = "https://api.spotify.com/v1/me/player/play"
    response = put(url, headers=get_auth_header(token))
    print(response.status_code)


# ---------- Playlists and queue ----------

def get_playlists(token):
    url = "https://api.spotify.com/v1/me/playlists?limit=50"
    response = get(url, headers=get_auth_header(token))
    return response.json()["items"]


def play_playlist(token, name):
    playlist = next((p for p in get_playlists(token) if p["name"].lower() == name.lower()), None)
    if playlist is None:
        print("Playlist not found")
        return
    url = "https://api.spotify.com/v1/me/player/play"
    data = {"context_uri": playlist["uri"]}
    response = put(url, data=json.dumps(data), headers=get_auth_header(token))
    print(response.status_code)


def add_to_queue(token, name):
    track = search_for_track(token, name)
    if track is None:
        return
    url = "https://api.spotify.com/v1/me/player/queue"
    response = post(url + f"?uri={track['uri']}", headers=get_auth_header(token))
    print(response.status_code)


def main():
    """Quick check that credentials work: print the current playback state."""
    token = refresh_token(client_id, client_secret)
    if token:
        print(get_playback_state(token))


if __name__ == "__main__":
    main()
