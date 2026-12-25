"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { nearbyPlaces, validLocation } = require("../static/js/distance.js");

const origin = { latitude: 30, longitude: 31 };
const cafe = { name: "Cafe", category: "cafe", ...origin };

test("nearest first across categories with alphabetical ties and an inclusive radius", () => {
  const hotel = { name: "Hotel", category: "hotel", latitude: 30, longitude: 32 };
  const bakery = { ...cafe, name: "Bakery" };
  const places = [hotel, cafe, bakery];
  const ranked = nearbyPlaces(places, origin, 100, "");
  assert.deepEqual(ranked.map(place => place.name), ["Bakery", "Cafe", "Hotel"]);
  const edge = ranked[2].km;
  assert.ok(Math.abs(edge - 96.297) < 0.001);
  assert.equal(nearbyPlaces(places, origin, edge, "hotel").length, 1);
  assert.deepEqual(nearbyPlaces(places, origin, edge - 0.001, "hotel"), []);
});

test("a zero radius preserves only co-located places", () => {
  const north = { ...cafe, latitude: 30.00001 };
  assert.deepEqual(nearbyPlaces([north, cafe], origin, 0, ""), [{ ...cafe, km: 0 }]);
});

for (const [latitude, longitude, valid] of [
  [-90, 180, true], [90, -180, true], [0, 0, true],
  [90.01, 0, false], [0, -180.01, false], [NaN, 31, false], [30, null, false],
]) {
  test(`location validity at (${latitude}, ${longitude}) is ${valid}`, () => {
    assert.equal(validLocation({ latitude, longitude }), valid);
  });
}
