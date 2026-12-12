/**
 * Login Page Basic Validation
 */

document.addEventListener('DOMContentLoaded', () => {
  const loginForm = document.getElementById('loginForm');
  if (!loginForm) return;

  loginForm.addEventListener('submit', (event) => {
    const usernameInput = document.getElementById('username');
    const passwordInput = document.getElementById('password');

    let isValid = true;

    if (!usernameInput.value.trim()) {
      usernameInput.classList.add('is-invalid');
      isValid = false;
    } else {
      usernameInput.classList.remove('is-invalid');
    }

    if (!passwordInput.value.trim()) {
      passwordInput.classList.add('is-invalid');
      isValid = false;
    } else {
      passwordInput.classList.remove('is-invalid');
    }

    if (!isValid) {
      event.preventDefault();
      event.stopPropagation();
    }
  });
});
