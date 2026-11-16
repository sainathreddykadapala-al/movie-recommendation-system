/**
 * CineMatch AI - Clean Login & Authentication Interactivity
 * 
 * Features:
 * - Password visibility toggle (eye / eye-slash)
 * - Form validation with feedback
 * - Form submit loading indicator
 */

document.addEventListener('DOMContentLoaded', () => {
    initLoginForm();
});

// ==========================================
// LOGIN & REGISTRATION FORM CONTROLLER
// ==========================================
function initLoginForm() {
    // 1. Password Visibility Toggle
    const toggleBtn = document.getElementById('togglePasswordBtn');
    const pwdInput = document.getElementById('password');
    const toggleIcon = document.getElementById('togglePasswordIcon');

    if (toggleBtn && pwdInput && toggleIcon) {
        toggleBtn.addEventListener('click', () => {
            if (pwdInput.type === 'password') {
                pwdInput.type = 'text';
                toggleIcon.classList.replace('fa-eye', 'fa-eye-slash');
            } else {
                pwdInput.type = 'password';
                toggleIcon.classList.replace('fa-eye-slash', 'fa-eye');
            }
        });
    }

    // 2. Form Submission Loading Spinner
    const loginForm = document.getElementById('loginForm');
    const submitBtn = document.getElementById('submitBtn');

    if (loginForm && submitBtn) {
        loginForm.addEventListener('submit', (e) => {
            if (!loginForm.checkValidity()) {
                loginForm.classList.add('was-validated');
                return;
            }

            // Disable button and show spinner to prevent duplicate submission
            submitBtn.disabled = true;
            submitBtn.innerHTML = `
                <span class="spinner-border spinner-border-sm me-2" role="status" aria-hidden="true"></span>
                <span>Signing In...</span>
            `;
        });
    }
}
