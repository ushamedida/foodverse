/* FOODVERSE Shared Frontend Helpers */
(function () {
  'use strict';

  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return '';
  }

  window.FOODVERSE = {
    csrfToken: () => getCookie('csrftoken'),

    toast(message, type = 'success') {
      const container = document.getElementById('fv-toast-container');
      if (!container) return;
      const bgMap = {
        success: 'bg-success',
        error: 'bg-danger',
        danger: 'bg-danger',
        warning: 'bg-warning text-dark',
        info: 'bg-dark',
      };
      const cls = bgMap[type] || 'bg-dark';
      const el = document.createElement('div');
      el.className = `toast align-items-center text-white ${cls} border-0 shadow`;
      el.setAttribute('role', 'alert');
      const wrap = document.createElement('div');
      wrap.className = 'd-flex';
      const body = document.createElement('div');
      body.className = 'toast-body fw-semibold';
      body.textContent = message;
      const closeBtn = document.createElement('button');
      closeBtn.type = 'button';
      closeBtn.className = 'btn-close btn-close-white me-2 m-auto';
      closeBtn.setAttribute('data-bs-dismiss', 'toast');
      wrap.appendChild(body);
      wrap.appendChild(closeBtn);
      el.appendChild(wrap);
      container.appendChild(el);
      const toast = new bootstrap.Toast(el, { delay: 3200 });
      toast.show();
      el.addEventListener('hidden.bs.toast', () => el.remove());
    },

    updateCartBadges(count) {
      document.querySelectorAll('[data-cart-badge]').forEach((badge) => {
        badge.textContent = count;
        badge.classList.toggle('d-none', Number(count) <= 0);
      });
    },
  };

  // Intercept AJAX Add-to-Cart forms for smooth app-like feel
  document.addEventListener('submit', async (event) => {
    const form = event.target.closest('form[data-ajax-cart]');
    if (!form) return;
    event.preventDefault();

    const submitBtn = form.querySelector('button[type="submit"]');
    const originalHTML = submitBtn ? submitBtn.innerHTML : '';
    if (submitBtn) {
      submitBtn.disabled = true;
      submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
    }

    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: new FormData(form),
        headers: {
          'X-Requested-With': 'XMLHttpRequest',
          'X-CSRFToken': window.FOODVERSE.csrfToken(),
        },
      });

      if (response.redirected) {
        window.location.href = response.url;
        return;
      }

      const data = await response.json();
      if (response.ok && data.ok) {
        window.FOODVERSE.updateCartBadges(data.cart_count);
        window.FOODVERSE.toast(data.message, 'success');
      } else {
        window.FOODVERSE.toast(data.message || 'Could not add item to cart.', 'danger');
      }
    } catch (err) {
      form.submit();
    } finally {
      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.innerHTML = originalHTML;
      }
    }
  });
})();
