#!/bin/bash

# Log file paths
BACKEND_LOG="backend.log"
FRONTEND_LOG="frontend.log"

# Function to stop processes on exit
cleanup() {
  echo "\nStopping backend and frontend..."
  kill $BACKEND_PID
  kill $FRONTEND_PID
  echo "Check $BACKEND_LOG for backend output."
  echo "Check $FRONTEND_LOG for frontend output."
  exit 0
}

# Trap SIGINT (Ctrl+C) to call cleanup function
trap cleanup SIGINT

# Start backend
echo "Starting backend..."
# Ensure uv is in your PATH or provide the full path to uv
# Redirect output to backend.log
uv run uvicorn wtime.server:app --host 127.0.0.1 --port 8000 > $BACKEND_LOG 2>&1 &
BACKEND_PID=$!

# Start frontend
echo "Starting frontend..."
cd frontend
# Install frontend dependencies if node_modules doesn't exist
if [ ! -d "node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm install
fi
# Redirect output to frontend.log
npm start > ../$FRONTEND_LOG 2>&1 &
FRONTEND_PID=$!
cd ..

echo "Backend PID: $BACKEND_PID"
echo "Frontend PID: $FRONTEND_PID"

echo "Both services are running. Press Ctrl+C to stop."

# Wait for processes to finish (or for Ctrl+C)
wait $BACKEND_PID
wait $FRONTEND_PID