# TripBuddy · ByteVoyagers

[Open the slides](https://abdelrahman22.pythonanywhere.com/demo) · [Live planner](https://abdelrahman22.pythonanywhere.com/plan) · [Source](https://github.com/Abdelrhamanhaitham22/TripBuddy)

## 90-second pitch

**1 · Start with the traveler**

You have six hours in Cairo and 1,500 Egyptian pounds. You love history. Where do you start?

**2 · Set the limits**

Choose history and culture, ask for a hidden gem and reserve 200 pounds for lunch and transport. TripBuddy checks what fits.

**3 · Show the first route**

Start at the Gayer-Anderson Museum, visit Cairo Citadel and finish at the Museum of Islamic Art. That leaves 310 pounds and 57 minutes.

**4 · Explain the recommendation**

Tap a pin for prices and visiting times. After each visit, the planner picks the nearest match that still fits.

**5 · Compare the alternative**

Prefer the Nile? Start at the Nilometer. You get a fourth stop and save 40 pounds for just four extra minutes.

**6 · Take a break**

Time for coffee. Search 152 Cairo places, find a nearby café and ask for the bill in Egyptian Arabic. The phrasebook works without AI.

**7 · Bring a friend**

Plan up to seven days. Optional AI helps choose between routes within budget. Share the itinerary by link without sharing personal expenses or ask the community about crowds.

**8 · Invite the judges**

Scan the code and try it. Where would you go with six hours in Cairo?

## Live demonstration

1. Choose **Plan a trip** on Home while signed out so saved preferences do not override the example. Keep 1,500 EGP, six hours, History, Culture and the hidden-gem switch on. Enter **200** for extras and choose **Generate My Trip**.
2. Point to the three numbered pins, 1,190 EGP total and 57 minutes left. Open **Visiting tips** and **Show on map** for Cairo Citadel.
3. Choose **Show all stops**, then **Try another route**. Verify four stops, 1,150 EGP total and 53 minutes left. Show the Nilometer pin.
4. If time allows, choose **Edit trip**, clear extras and set the budget to **0**. With the same interests the Hanging Church has free admission. Transport still costs extra.
5. Open Cairo guide and choose Find nearby places. Pick a landmark, select Cafés and expand the radius if needed. No GPS permission is necessary.
6. In Assistant, open the phrasebook and point to the bill request. If the free AI quota is available, opt in and translate a short original sentence. Never enter personal information.
7. Open Community and filter by Question. Explain that registered travelers can post and admins can review reports. Avoid publishing test content on the live site.
8. Return to the last slide and leave the QR code visible.

## Questions from judges

**What makes it smart?** The planner filters by interests, reserves extras and checks each possible stop against the remaining money and time. It uses a deterministic nearest-neighbor rule. A different first stop can change the entire route. It does not guarantee the shortest or cheapest route.

**How reliable are the figures?** Fees estimate admission for one international adult. We use straight-line distances at 15 km/h plus ten minutes per transfer. The estimate excludes the journey to the first stop and home. Opening hours appear in the tips and travelers should check them separately. Live traffic and time-of-day scheduling are future work.

**What happens if AI is unavailable?** The local planner still calculates itineraries. The assistant can search Cairo listings and the phrasebook remains available. The hosted site still needs a connection.

**How does the free deployment work?** Flask and SQLite run on PythonAnywhere. Optional AI uses the Workers Free quota. A shared trip link can be revoked, and editing the trip invalidates it.

**What would you build next?** Add a start time and check each arrival against opening hours. Then compare estimated transfers with real journeys before expanding to another city.

## Before the event

- Check the PythonAnywhere expiry date in the Web dashboard. Renew before 25 January 2027 and check that the new date covers the event.
- Recheck fees and opening hours using the source links in `data/attractions.json`. Test the example on the venue network and scan the QR code from a second device.
- Extract the offline kit before presenting. Open `static/demo/index.html` and use the arrow keys to move through eight slides. The screenshots illustrate the original planner. The live interface now includes multi-day controls. If the web app is unreachable, play `static/demo/walkthrough.mp4` and narrate the four screenshots. The final frame links to Home.
- For a local interactive backup, run the setup in the README before leaving for the venue. Without internet, the itinerary still works but the street tiles may be unavailable.
