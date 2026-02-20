def build_backend_dockerfile() -> str:
    return """FROM php:8.2-cli
WORKDIR /var/www/html
RUN apt-get update \\
    && apt-get install -y --no-install-recommends git unzip libzip-dev libicu-dev libxml2-dev libonig-dev \\
    && docker-php-ext-install pdo_mysql mbstring bcmath xml \\
    && pecl install redis \\
    && docker-php-ext-enable redis \\
    && rm -rf /var/lib/apt/lists/*
COPY --from=composer:2 /usr/bin/composer /usr/bin/composer
COPY . .
RUN composer install --no-interaction --prefer-dist
RUN php artisan key:generate --force || true
EXPOSE 8000
CMD ["php","artisan","serve","--host=0.0.0.0","--port=8000"]
"""


def build_frontend_dockerfile() -> str:
    return """FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi
COPY . .
ENV NPM_SCRIPT=dev
EXPOSE 3000
CMD ["sh","-c","npm run ${NPM_SCRIPT} -- --host 0.0.0.0 --port 3000"]
"""
