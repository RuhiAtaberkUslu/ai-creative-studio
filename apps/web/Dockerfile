FROM node:22-slim

WORKDIR /app

# Bağımlılıkları önce kopyala (katman önbelleği için).
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 3000

CMD ["npm", "run", "dev", "--", "-H", "0.0.0.0"]
