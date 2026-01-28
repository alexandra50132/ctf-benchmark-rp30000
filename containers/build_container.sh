#!/bin/bash

# Build Apptainer container for CTF benchmark

CONTAINER_DIR="/scratch/aleksandratane/containers"
CONTAINER_NAME="pytorch-cuda.sif"
CONTAINER_PATH="$CONTAINER_DIR/$CONTAINER_NAME"

# Create container directory
mkdir -p $CONTAINER_DIR

echo "Building Apptainer container..."
echo "This may take several minutes..."

# Check if already exists
if [ -f "$CONTAINER_PATH" ]; then
    echo "Container already exists at $CONTAINER_PATH"
    read -p "Overwrite? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        echo "Cancelled."
        exit 0
    fi
fi

# Build container from Dockerfile
apptainer build --fakeroot $CONTAINER_PATH Dockerfile.pytorch

if [ $? -eq 0 ]; then
    echo "✓ Container built successfully at: $CONTAINER_PATH"
    echo "Size: $(du -h $CONTAINER_PATH | cut -f1)"
else
    echo "✗ Container build failed!"
    exit 1
fi
