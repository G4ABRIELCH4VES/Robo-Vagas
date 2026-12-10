FROM nginx:1.28-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html styles.css forms.css guidance.css app.js multiselect.js profile-wizard.js browser-access.js favicon.svg /usr/share/nginx/html/
HEALTHCHECK --interval=15s --timeout=3s --retries=5 CMD wget -q -O /dev/null http://127.0.0.1/health || exit 1

