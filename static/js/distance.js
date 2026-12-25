"use strict";

function validLocation({ latitude, longitude }) {
  return Number.isFinite(latitude) && Math.abs(latitude) <= 90 &&
    Number.isFinite(longitude) && Math.abs(longitude) <= 180;
}

function distanceKm(origin, place) {
  const radians = Math.PI / 180;
  const latDelta = (place.latitude - origin.latitude) * radians;
  const lonDelta = (place.longitude - origin.longitude) * radians;
  const haversine = Math.sin(latDelta / 2) ** 2 +
    Math.cos(origin.latitude * radians) * Math.cos(place.latitude * radians) *
    Math.sin(lonDelta / 2) ** 2;
  const earthRadiusKm = 6371;
  return 2 * earthRadiusKm * Math.asin(Math.min(1, Math.sqrt(haversine)));
}

function nearbyPlaces(places, origin, radiusKm, category) {
  return places
    .filter(place => !category || place.category === category)
    .map(place => ({ ...place, km: distanceKm(origin, place) }))
    .filter(place => place.km <= radiusKm)
    .sort((a, b) => a.km - b.km || a.name.localeCompare(b.name, "en"));
}

if (typeof module !== "undefined") {
  module.exports = { nearbyPlaces, validLocation };
}
