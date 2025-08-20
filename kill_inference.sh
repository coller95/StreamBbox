#!/bin/bash
echo "Killing any existing inference processes..."
lsof -ti :5555 | xargs -r kill
sleep 1
echo "Port 5555 should now be free"
lsof -i :5555 || echo "✅ Port 5555 is available"