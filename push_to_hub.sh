#!/bin/bash

# Stop script on error
set -e

# 1. Ask for Docker Hub Username
read -p "Enter your Docker Hub Username: " DOCKER_ID

if [ -z "$DOCKER_ID" ]; then
    echo "Error: Docker Hub Username is required."
    exit 1
fi

echo "--- 1. Login to Docker Hub ---"
docker login

echo "--- 2. Build Images for Specific Platform (amd64 is standard for servers) ---"
# Note: To support both Mac (arm64) and standard Linux servers (amd64), 
# we usually use 'docker buildx', but for simplicity we will build for current architecture first.
# Or if you want to force linux/amd64 for global server distribution:
# docker build --platform linux/amd64 -t $DOCKER_ID/reflens-backend:latest ./backend
# docker build --platform linux/amd64 -t $DOCKER_ID/reflens-frontend:latest ./frontend

echo "Building Backend..."
docker build -t $DOCKER_ID/reflens-backend:latest ./backend

echo "Building Frontend..."
docker build -t $DOCKER_ID/reflens-frontend:latest ./frontend

echo "--- 3. Push Images to Docker Hub ---"
echo "Pushing Backend..."
docker push $DOCKER_ID/reflens-backend:latest

echo "Pushing Frontend..."
docker push $DOCKER_ID/reflens-frontend:latest

echo "--- Done! ---"
echo "Now anyone can run your app using the docker-compose.release.yml file."
