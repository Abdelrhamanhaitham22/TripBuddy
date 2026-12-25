"use strict";

const mapPanel = document.querySelector("#map-panel");
const mapStatus = document.querySelector("#map-status");
const fitRoute = document.querySelector("#fit-route");
let tripMap;

function clearTripMap() {
  tripMap?.remove();
  tripMap = null;
  fitRoute.onclick = null;
  mapPanel.hidden = true;
  mapStatus.hidden = true;
}

function mapWarning(message) {
  mapStatus.textContent = message;
  mapStatus.hidden = false;
}

function addStreetLayer() {
  const streets = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
  });
  streets.on("loading", () => { mapStatus.hidden = true; });
  streets.on("tileerror", () => {
    mapWarning("Some streets couldn't load. You can still use the numbered stops below.");
  });
  streets.addTo(tripMap);
}

function stopPopup(stop, number) {
  const popup = document.createElement("div");
  const title = document.createElement("b");
  title.textContent = number + ". " + stop.name;
  const description = document.createElement("div");
  description.textContent = "Day " + stop.day + " - " + visitSummary(stop);
  popup.append(title, description);
  if (stop.is_hidden_gem) popup.append("Hidden gem");
  return popup;
}

function addStopMarker(stop, index) {
  const number = index + 1;
  const icon = L.divIcon({
    className: stop.is_hidden_gem ? "stop-pin gem-pin" : "stop-pin",
    html: String(number), iconSize: [34, 34], popupAnchor: [0, -17],
  });
  const point = [stop.latitude, stop.longitude];
  const marker = L.marker(point, {icon, title: number + ". " + stop.name}).addTo(tripMap);
  marker.getElement().setAttribute("aria-label", "Stop " + number + ", " + stop.name);
  marker.bindPopup(stopPopup(stop, number), {
    maxWidth: 175, autoPanPaddingTopLeft: [12, 84], autoPanPaddingBottomRight: [12, 30],
  });
  linkStopCard(marker, stop, index);
}

function linkStopCard(marker, stop, index) {
  const button = document.querySelectorAll(".locate")[index];
  button.hidden = false;
  button.setAttribute("aria-label", "Show " + stop.name + " on map");
  button.onclick = () => {
    mapPanel.scrollIntoView({block: "nearest"});
    tripMap.setView(marker.getLatLng(), 16, {animate: false});
    marker.openPopup();
    marker.getElement().focus({preventScroll: true});
  };
}

function drawTrip(stops) {
  const points = stops.map(stop => [stop.latitude, stop.longitude]);
  for (const day of new Set(stops.map(stop => stop.day))) {
    const route = points.filter((point, index) => stops[index].day === day);
    if (route.length < 2) continue;
    L.polyline(route, {
      color: "#075e59", weight: 4, dashArray: "7 8", interactive: false,
    }).addTo(tripMap);
  }
  function fitStops() {
    tripMap.closePopup();
    tripMap.fitBounds(points, {padding: [42, 42], maxZoom: 16, animate: false});
  }
  fitRoute.onclick = fitStops;
  tripMap.on("resize", fitStops);
  fitStops();
  // Leaflet creates marker elements only once the initial viewport exists.
  stops.forEach(addStopMarker);
}

function showTripMap(stops) {
  mapPanel.hidden = false;
  document.querySelector("#map-caption").textContent = stops.length === 1
    ? "Select the pin for visit details."
    : "Dashed lines show visit order only. Select a pin for details.";
  tripMap = L.map("map", {scrollWheelZoom: false});
  addStreetLayer();
  drawTrip(stops);
}
