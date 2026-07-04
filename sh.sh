#!/bin/sh

if [ -z "$TOKEN" ]; then
  echo "❌ Debes definir TOKEN en el entorno."
  exit 1
fi

echo "🚀 Ejecutando: python3 bot.py -T $TOKEN"
python3 bot.py -t "$TOKEN"
