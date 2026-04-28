# Build the React frontend in a lightweight Node.js image.
FROM node:18-alpine AS builder

# Set the working directory for the frontend source.
WORKDIR /app

# Copy package metadata first so Docker can cache dependency installation.
COPY package.json package-lock.json ./

# Install frontend dependencies needed for the production build.
RUN npm ci

# Copy the rest of the frontend source files into the build stage.
COPY . .

# Produce an optimized static build for Nginx to serve.
RUN npm run build

# Serve the built frontend from a minimal Nginx runtime image.
FROM nginx:alpine

# Copy the custom Nginx config so client-side routes fall back to index.html.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy the built static assets from the builder stage into Nginx's web root.
COPY --from=builder /app/dist /usr/share/nginx/html

# Document the port exposed by the frontend web server.
EXPOSE 80

# Start Nginx in the foreground so the container stays alive.
CMD ["nginx", "-g", "daemon off;"]
