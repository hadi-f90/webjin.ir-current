(function () {
    const root = document.documentElement;
    const themeOptions = ['system', 'light', 'dark'];
    let preference = 'system';
    let systemTheme = window.matchMedia('(prefers-color-scheme: dark)');

    try {
        const savedPreference = localStorage.getItem('theme');
        if (themeOptions.includes(savedPreference)) {
            preference = savedPreference;
        }
    } catch (error) {
        console.warn('Unable to read the saved theme preference.', error);
    }

    function resolvedTheme() {
        return preference === 'system'
            ? (systemTheme.matches ? 'dark' : 'light')
            : preference;
    }

    function applyTheme() {
        const currentTheme = resolvedTheme();
        root.setAttribute('data-theme', currentTheme);
        root.setAttribute('data-theme-preference', preference);
        const toggle = document.getElementById('themeToggle');
        const icon = document.getElementById('themeIcon');
        if (toggle && icon) {
            updateThemeIcon(icon, preference);
            toggle.setAttribute('aria-label', `حالت نمایش: ${preferenceLabel(preference)}`);
            toggle.setAttribute('title', `حالت نمایش: ${preferenceLabel(preference)}`);
        }
    }

    function preferenceLabel(value) {
        return {
            system: 'هماهنگ با دستگاه',
            light: 'روشن',
            dark: 'تیره'
        }[value];
    }

    function updateThemeIcon(icon, value) {
        icon.classList.toggle('bi-circle-half', value === 'system');
        icon.classList.toggle('bi-sun-fill', value === 'light');
        icon.classList.toggle('bi-moon-fill', value === 'dark');
    }

    applyTheme();
    systemTheme.addEventListener('change', function () {
        if (preference === 'system') applyTheme();
    });

    document.addEventListener('DOMContentLoaded', function () {
        const toggle = document.getElementById('themeToggle');
        if (!toggle) return;
        applyTheme();
        toggle.addEventListener('click', function () {
            preference = themeOptions[(themeOptions.indexOf(preference) + 1) % themeOptions.length];
            applyTheme();

            try {
                localStorage.setItem('theme', preference);
            } catch (error) {
                console.warn('Unable to save the theme preference.', error);
            }
        });
    });
})();
