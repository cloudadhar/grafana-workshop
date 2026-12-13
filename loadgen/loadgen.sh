#!/bin/sh
# Sends steady traffic to the app so dashboards have data to show.
APP=${APP_URL:-http://app:5000}
echo "loadgen: sending traffic to $APP"
i=0
while true; do
  i=$((i + 1))
  wget -qO- "$APP/api/products" >/dev/null 2>&1 || true
  wget -qO- "$APP/api/products" >/dev/null 2>&1 || true
  wget -qO- "$APP/api/checkout" >/dev/null 2>&1 || true
  # every 10th loop, hit the slow endpoint
  if [ $((i % 10)) -eq 0 ]; then
    wget -qO- "$APP/api/slow" >/dev/null 2>&1 || true
  fi
  sleep 0.5
done
