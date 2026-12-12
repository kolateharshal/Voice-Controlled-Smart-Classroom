/**
 * Profile Page Validation & Modal Actions
 */

document.addEventListener('DOMContentLoaded', () => {
  // 1. Password Change Modal Validation
  const changePasswordForm = document.querySelector('#changePasswordModal form');
  if (changePasswordForm) {
    changePasswordForm.addEventListener('submit', (e) => {
      const newPw = document.getElementById('new_password').value;
      const confirmPw = document.getElementById('confirm_new_password').value;

      if (newPw !== confirmPw) {
        e.preventDefault();
        alert('New passwords do not match!');
      }
    });
  }

  // 2. Delete Account Confirmation Validation
  const deleteAccountForm = document.querySelector('#deleteAccountModal form');
  if (deleteAccountForm) {
    deleteAccountForm.addEventListener('submit', (e) => {
      const confirmVal = document.getElementById('confirm_delete').value.trim();
      if (confirmVal !== 'DELETE') {
        e.preventDefault();
        alert('Please type DELETE in uppercase to confirm account deletion.');
      }
    });
  }
});
