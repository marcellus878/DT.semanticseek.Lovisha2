document.addEventListener("DOMContentLoaded", () => {
    const map = document.getElementById("map");
    const marker = document.getElementById("marker");

    if (!map) return;

    map.addEventListener("click", function(e) {
        const rect = map.getBoundingClientRect();

        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;

        document.getElementById("x").value = x;
        document.getElementById("y").value = y;

        marker.style.left = x + "px";
        marker.style.top = y + "px";
        marker.style.display = "block";
    });
});