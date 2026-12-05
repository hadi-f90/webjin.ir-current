// Custom JavaScript
document.addEventListener('error', function (event) {
    const image = event.target;
    if (!(image instanceof HTMLImageElement) || !image.dataset.fallbackText) return;

    const fallback = document.createElement('span');
    fallback.className = image.classList.contains('website-icon')
        ? 'website-icon-fallback'
        : `${image.className} website-image-fallback`;
    if (
        image.classList.contains('website-icon')
        && Number(image.getAttribute('width')) >= 48
    ) {
        fallback.classList.add('website-icon-fallback-large');
    }
    fallback.textContent = image.dataset.fallbackText;
    fallback.setAttribute('role', 'img');
    fallback.setAttribute(
        'aria-label',
        image.dataset.fallbackLabel || 'تصویر وب‌سایت در دسترس نیست'
    );
    image.replaceWith(fallback);
}, true);

document.addEventListener('DOMContentLoaded', function() {
    document.addEventListener('submit', function (event) {
        const form = event.target.closest('form[data-confirm-message]');
        if (form && !window.confirm(form.dataset.confirmMessage)) {
            event.preventDefault();
        }
    });

    // Auto-hide alerts after 5 seconds
    setTimeout(function() {
        const alerts = document.querySelectorAll('.alert:not([data-persistent-alert])');
        alerts.forEach(function(alert) {
            const bsAlert = new bootstrap.Alert(alert);
            bsAlert.close();
        });
    }, 5000);

    // Add smooth scrolling
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            document.querySelector(this.getAttribute('href')).scrollIntoView({
                behavior: 'smooth'
            });
        });
    });
});

// Keep navbar solid and mark scroll state for shadow emphasis
document.addEventListener('DOMContentLoaded', function () {
    var nav = document.querySelector('.navbar.sticky-top, .navbar.navbar-theme');
    if (!nav) return;
    function onScroll() {
        if (window.scrollY > 8) {
            nav.classList.add('scrolled');
        } else {
            nav.classList.remove('scrolled');
        }
    }
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
});

document.addEventListener('DOMContentLoaded', function () {
    const copyButton = document.querySelector('[data-copy-url]');
    const shareStatus = document.getElementById('shareStatus');
    if (!copyButton || !shareStatus) return;

    copyButton.addEventListener('click', async function () {
        try {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                try {
                    await navigator.clipboard.writeText(copyButton.dataset.copyUrl);
                    shareStatus.textContent = 'پیوند کپی شد.';
                    return;
                } catch (_clipboardError) {
                    // Fall back when clipboard access is unavailable or denied.
                }
            }

            const temporaryInput = document.createElement('textarea');
            temporaryInput.value = copyButton.dataset.copyUrl;
            temporaryInput.setAttribute('readonly', '');
            temporaryInput.style.position = 'fixed';
            temporaryInput.style.opacity = '0';
            document.body.appendChild(temporaryInput);
            let copied = false;
            try {
                temporaryInput.select();
                copied = document.execCommand('copy');
            } finally {
                temporaryInput.remove();
            }
            if (!copied) throw new Error('Clipboard copy was rejected.');
            shareStatus.textContent = 'پیوند کپی شد.';
        } catch (error) {
            shareStatus.textContent = 'کپی پیوند انجام نشد؛ نشانی را از نوار مرورگر کپی کنید.';
            console.error('Unable to copy the website link:', error);
        }
    });
});
