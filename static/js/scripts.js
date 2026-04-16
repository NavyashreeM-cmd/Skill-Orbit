document.addEventListener('DOMContentLoaded', function() {
    const form = document.querySelector('form');
    form.addEventListener('submit', function(event) {
        event.preventDefault();
        const title = document.querySelector('input[name="title"]').value;
        // Additional JavaScript logic can be added here
    });
});