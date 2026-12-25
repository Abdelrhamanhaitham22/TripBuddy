"use strict";

const slides = Array.from(document.querySelectorAll("section"));
const controls = document.querySelector("nav");
const previous = document.querySelector("#previous");
const next = document.querySelector("#next");

function currentSlide() {
  const middle = window.innerHeight / 2;
  return slides.findLastIndex(slide => slide.getBoundingClientRect().top <= middle);
}

function updateControls() {
  const index = currentSlide();
  previous.disabled = index === 0;
  next.disabled = index === slides.length - 1;
  const counter = controls.querySelector("output");
  const position = (index + 1) + " / " + slides.length;
  if (counter.value !== position) counter.value = position;
}

function advance(offset) {
  slides[currentSlide() + offset]?.scrollIntoView();
}

previous.onclick = () => advance(-1);
next.onclick = () => advance(1);
document.addEventListener("keydown", event => {
  if (event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.key === "ArrowRight") advance(1);
  if (event.key === "ArrowLeft") advance(-1);
});
window.addEventListener("scroll", updateControls);
window.addEventListener("resize", updateControls);
controls.hidden = false;
updateControls();
