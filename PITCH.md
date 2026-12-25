# TripBuddy · ByteVoyagers

[Open the slides](https://abdelrahman22.pythonanywhere.com/demo) · [Live planner](https://abdelrahman22.pythonanywhere.com/) · [Source](https://github.com/Abdelrhamanhaitham22/TripBuddy)

## 90-second pitch

**1 · Start with the traveler**

Imagine you’ve got six hours in Cairo and 1,500 Egyptian pounds. You’d love to see historic Cairo, and you’d like to discover somewhere you’ve never heard of. Where do you start?

**2 · Set the limits**

A map can tell you where the museums are. You still have to add up ticket prices, allow time between visits and leave enough for lunch. With TripBuddy, you set aside 200 pounds for food and transport, pick history and culture, and ask for a hidden gem.

**3 · Show the first route**

We start at the Gayer-Anderson Museum. Then we visit Cairo Citadel and the Museum of Islamic Art. That’s four and a half hours visiting, plus 33 minutes between stops. Even with extras, we have 310 pounds and 57 minutes left.

**4 · Explain the recommendation**

Our guide covers 15 Cairo attractions. After each visit, TripBuddy checks which places still fit and chooses the closest match. Tap a pin to see what the next stop costs and how long to allow.

**5 · Compare the alternative**

What if we started by the Nile? One click gives us four stops, beginning at the Nilometer. That route takes four minutes longer and saves 40 pounds.

**6 · Invite the judges**

Scan the code and try your own version. What would you choose with six hours in Cairo?

## Live demonstration

1. Open a fresh planner tab. Keep 1,500 EGP, six hours, History, Culture and the hidden-gem switch on. Enter **200** for extras and choose **Generate My Trip**.
2. Point to the three numbered pins, 1,190 EGP total and 57 minutes left. Open **Visiting tips** and **Show on map** for Cairo Citadel.
3. Choose **Show all stops**, then **Try another route**. Verify four stops, 1,150 EGP total and 53 minutes left. Show the Nilometer pin.
4. If time allows, choose **Edit trip**, clear extras and set the budget to **0**. With the same interests the Hanging Church has free admission. Transport still costs extra.
5. Return to the last slide and leave the QR code visible.

## Questions from judges

**What makes it smart?** The planner filters by interests, reserves extras and checks each possible stop against the remaining money and time. It uses a deterministic nearest-neighbor rule. A different first stop can change the entire route. It does not guarantee the shortest or cheapest route.

**How reliable are the figures?** Fees estimate admission for one international adult. We use straight-line distances at 15 km/h plus ten minutes per transfer. The estimate excludes the journey to the first stop and home. Opening hours appear in the tips and travelers should check them separately. Live traffic and time-of-day scheduling are future work.

**What would you build next?** Add a start time and check each arrival against opening hours. Then compare estimated transfers with real journeys before expanding to another city.

## Before the event

- Check the PythonAnywhere expiry date in the Web dashboard. Renew before 25 January 2027 and check that the new date covers the event.
- Recheck fees and opening hours using the source links in `data/attractions.json`. Test the example on the venue network and scan the QR code from a second device.
- Extract the offline kit before presenting. Open `static/demo/index.html` and use the arrow keys. If the web app is unreachable, play `static/demo/walkthrough.mp4` and narrate the four screenshots. The final frame links to the live planner.
- For a local interactive backup, run the setup in the README before leaving for the venue. Without internet, the itinerary still works but the street tiles may be unavailable.
