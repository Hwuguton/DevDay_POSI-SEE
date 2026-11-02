FROM nginx:stable-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html style.css monitor.css app.js logic.js /usr/share/nginx/html/
EXPOSE 8000
