"use strict";

const originSelect = document.querySelector("#origin");
const kind = document.querySelector("#kind");
const radius = document.querySelector("#radius");
const locate = document.querySelector("#locate");
const locationStatus = document.querySelector("#location-status");
const defaultOrigin = originSelect.value;
const places = Array.from(originSelect.options).slice(1).map(option => ({
  name: option.text,
  url: option.value,
  area: option.dataset.area,
  category: option.dataset.category,
  latitude: Number(option.dataset.latitude),
  longitude: Number(option.dataset.longitude),
}));
let deviceLocation;
let locationRequest = 0;

function placeCard(place) {
  const card = document.createElement("article");
  const distance = document.createElement("b");
  distance.textContent = place.km < 1 ? Math.round(place.km * 1000) + " m" : place.km.toFixed(2) + " km";
  const heading = document.createElement("h3");
  const link = document.createElement("a");
  link.href = place.url;
  link.textContent = place.name;
  heading.append(link);
  const details = document.createElement("small");
  details.textContent = place.category + " · " + place.area;
  card.append(distance, heading, details);
  return card;
}

function showNearby() {
  const origin = deviceLocation ?? places.find(place => place.url === originSelect.value);
  const matches = nearbyPlaces(places, origin, Number(radius.value), kind.value)
    .filter(place => place.url !== originSelect.value);
  const total = matches.length;
  document.querySelector("#count").textContent = total
    ? `${total} ${total === 1 ? "place" : "places"} near ${origin.name}`
    : "No matches in this radius. Try a wider area or another category.";
  document.querySelector("#matches").replaceChildren(...matches.map(placeCard));
}

function useLandmark() {
  locationRequest++;
  locate.disabled = false;
  deviceLocation = undefined;
  locate.textContent = "Use my location";
  locationStatus.textContent = "";
  showNearby();
}

function locationFailed(error) {
  locate.disabled = false;
  const reasons = { 1: "Location access denied.", 3: "Location request timed out." };
  locationStatus.textContent = (reasons[error.code] ?? "Location unavailable.") +
    " Showing the selected starting point. Choose another or retry.";
}

function usePosition({ coords }) {
  if (!validLocation(coords)) {
    locationFailed({});
    return;
  }
  deviceLocation = { latitude: coords.latitude, longitude: coords.longitude, name: "your location" };
  originSelect.value = "";
  locate.disabled = false;
  locate.textContent = "Clear location";
  locationStatus.textContent = `Estimated location accuracy: ${Math.ceil(coords.accuracy)} m.`;
  showNearby();
}

function toggleLocation() {
  if (deviceLocation) {
    originSelect.value = defaultOrigin;
    useLandmark();
    return;
  }
  if (!navigator.geolocation) {
    locationFailed({});
    return;
  }
  locate.disabled = true;
  locationStatus.textContent = "Finding your location…";
  const request = ++locationRequest;
  navigator.geolocation.getCurrentPosition(
    position => { if (request === locationRequest) usePosition(position); },
    error => { if (request === locationRequest) locationFailed(error); },
    { timeout: 10000 },
  );
}

window.addEventListener("pagehide", () => {
  if (deviceLocation) originSelect.value = defaultOrigin;
  useLandmark();
});
locate.addEventListener("click", toggleLocation);
originSelect.addEventListener("change", useLandmark);
kind.addEventListener("change", showNearby);
radius.addEventListener("change", showNearby);
document.querySelector("#nearby-controls").hidden = false;
showNearby();
