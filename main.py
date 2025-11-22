import re
import requests

def detect_place(sentence: str):
    sentence = sentence.lower()

    # Split into segments (sentences or clauses)
    clauses = re.split(r"[.?!,]", sentence)
    clauses = [c.strip() for c in clauses if c.strip()]

    # Keywords indicating a phrase contains a destination
    place_keywords = [
        "go to", "going to", "visit", "travel to", "trip to",
        "heading to", "visiting", "planning to go to"
    ]

    for clause in clauses:
        for key in place_keywords:
            if key in clause:
                possible_place = clause.split(key)[-1].strip()
                possible_place = re.sub(r"[^a-zA-Z\s]", "", possible_place).strip()
                if validate_place(possible_place):
                    return possible_place.title()

    for clause in clauses:
        cleaned = re.sub(r"[^a-zA-Z\s]", "", clause).strip()
        if validate_place(cleaned):
            return cleaned.title()

    first_clause_words = re.findall(r"[a-zA-Z]+", clauses[0])
    blacklist = {"weather", "there", "hows", "how", "the", "is", "teh", "in", "to"}

    filtered = [w for w in first_clause_words if w not in blacklist]

    for size in [3, 2, 1]:
        if len(filtered) >= size:
            possible_place = " ".join(filtered[-size:])
            if validate_place(possible_place):
                return possible_place.title()

    return None


def validate_place(place):
    if not place or len(place) < 2:
        return False

    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": place,
        "format": "json",
        "limit": 1,
        "countrycodes": "in"
    }

    try:
        res = requests.get(url, params=params, headers={"User-Agent": "Inkle-Assignment"})
        data = res.json()
        return len(data) > 0
    except:
        return False


def get_coordinates(place):
    url = "https://nominatim.openstreetmap.org/search"
    params = {
        "q": place,
        "format": "json",
        "limit": 1,
        "countrycodes": "in"
    }

    res = requests.get(url, params=params, headers={"User-Agent": "Inkle-Assignment"})
    data = res.json()
    return float(data[0]["lat"]), float(data[0]["lon"])

# WEATHER AGENT
def weather_agent(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "current_weather": True,
        "hourly": "precipitation_probability"
    }

    res = requests.get(url, params=params)
    data = res.json()

    current = data.get("current_weather", {})
    temp = current.get("temperature")
    current_time = current.get("time")   

    hourly_times = data.get("hourly", {}).get("time", [])
    rain_probs = data.get("hourly", {}).get("precipitation_probability", [])

    # Match rain probability to current hour
    rain_prob = 0
    if current_time in hourly_times:
        idx = hourly_times.index(current_time)
        rain_prob = rain_probs[idx]
    else:
        rain_prob = rain_probs[0] if rain_probs else 0

    return temp, rain_prob

# ATTENTION AGENT 
def places_agent(lat, lon):
    overpass_url = "https://overpass-api.de/api/interpreter"

    query = f"""
    [out:json][timeout:50];

    (
      node(around:30000,{lat},{lon})[tourism=attraction];
      node(around:30000,{lat},{lon})[tourism=museum];
      node(around:30000,{lat},{lon})[tourism=viewpoint];
      node(around:30000,{lat},{lon})[tourism=gallery];
      node(around:30000,{lat},{lon})[tourism=theme_park];
      node(around:30000,{lat},{lon})[tourism=zoo];
      node(around:30000,{lat},{lon})[tourism=monument];

      node(around:30000,{lat},{lon})[natural=waterfall];
      node(around:30000,{lat},{lon})[natural=lake];
      node(around:30000,{lat},{lon})[natural=beach];
      node(around:30000,{lat},{lon})[natural=peak];

      node(around:30000,{lat},{lon})[leisure=park];
      node(around:30000,{lat},{lon})[leisure=garden];
      node(around:30000,{lat},{lon})[wildlife=sanctuary];

      node(around:30000,{lat},{lon})[amenity=place_of_worship];
    );

    out;
    """

    res = requests.post(overpass_url, data={"data": query})
    data = res.json()

    names = []
    for el in data.get("elements", []):
        if "tags" in el and "name" in el["tags"]:
            names.append(el["tags"]["name"])

    names = list(dict.fromkeys(names))

    return names[:5]

def wants_weather(sentence):
    return any(w in sentence.lower() for w in ["weather", "temperature", "rain"])


def wants_places(sentence):
    return any(w in sentence.lower() for w in ["place", "visit", "attractions", "tourist", "see"])

# PARENT AGENT
def tourism_parent_agent(sentence):
    place = detect_place(sentence)

    if not place:
        return "I couldn't figure out which place you want to visit."

    lat, lon = get_coordinates(place)

    response = []

    if wants_weather(sentence):
        temp, rain = weather_agent(lat, lon)
        response.append(
            f"In {place}, the temperature is {temp}°C with a {rain}% chance of rain."
        )

    if wants_places(sentence):
        places = places_agent(lat, lon)
        if places:
            formatted = "\n- " + "\n- ".join(places)
            response.append(f"Here are some tourist attractions in {place}:{formatted}")
        else:
            response.append(f"No major tourist attractions found in {place}.")

    # Default → If only place is asked
    if not wants_weather(sentence) and not wants_places(sentence):
        places = places_agent(lat, lon)
        formatted = "\n- " + "\n- ".join(places)
        response.append(f"Here are some tourist attractions in {place}:{formatted}")

    return " ".join(response)

# CLI
if __name__ == "__main__":
    user_input = input("Enter your travel sentence: ")
    print("\n" + tourism_parent_agent(user_input))