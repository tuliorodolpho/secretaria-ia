from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import requests
import json
from datetime import datetime, timedelta

app = Flask(__name__)
CORS(app)

# Configurações
OPENAI_KEY = os.getenv('OPENAI_API_KEY')
EVOLUTION_URL = os.getenv('EVOLUTION_API_URL')
EVOLUTION_KEY = os.getenv('EVOLUTION_API_KEY')

meu_numero = None
eventos = []

def enviar_whatsapp(numero, mensagem):
    """Envia mensagem via Evolution API"""
    try:
        numero_limpo = numero.replace('@s.whatsapp.net', '').replace('@c.us', '')

        response = requests.post(
            f"{EVOLUTION_URL}/message/sendText/secretaria",
            json={'number': numero_limpo, 'text': mensagem},
            headers={'apikey': EVOLUTION_KEY}
        )
        print(f"✅ Mensagem enviada: {response.status_code}")
    except Exception as e:
        print(f"❌ Erro: {e}")

def processar_ia(texto):
    """Processa com OpenAI"""
    try:
        hoje = datetime.now()
        amanha = hoje + timedelta(days=1)

        prompt = f"""Analise e responda JSON:
Hoje: {hoje.strftime('%Y-%m-%d')}
Amanhã: {amanha.strftime('%Y-%m-%d')}

Se tiver HORA = compromisso
Se "anota" = anotacao

JSON: {{"tipo": "compromisso|anotacao", "titulo": "texto", "data": "YYYY-MM-DD", "hora": "HH:MM"}}

Texto: {texto}"""

        response = requests.post(
            'https://api.openai.com/v1/chat/completions',
            json={
                'model': 'gpt-4o-mini',
                'messages': [{'role': 'user', 'content': prompt}],
                'response_format': {'type': 'json_object'}
            },
            headers={'Authorization': f'Bearer {OPENAI_KEY}'}
        )

        return json.loads(response.json()['choices'][0]['message']['content'])
    except:
        return {'tipo': 'anotacao', 'titulo': texto, 'data': None, 'hora': None}

@app.route('/webhook', methods=['POST'])
def webhook():
    """Webhook do WhatsApp"""
    global meu_numero

    try:
        data = request.json

        if data.get('key', {}).get('fromMe'):
            return jsonify({'ok': True})

        mensagem = data.get('message', {}).get('conversation', '')
        remetente = data.get('key', {}).get('remoteJid', '')

        if not meu_numero:
            meu_numero = remetente

        texto = mensagem.lower().strip()

        # Comandos
        if texto in ['menu', 'ajuda']:
            resposta = """🤖 *SECRETÁRIA IA*

📝 Comandos:
• "Reunião amanhã 15h"
• "Anota: comprar leite"
• *agenda* - ver eventos

Seja natural!"""

        elif texto == 'agenda':
            if not eventos:
                resposta = '✨ Nenhum compromisso!'
            else:
                resposta = '📅 *Compromissos:*\n\n'
                for e in eventos:
                    resposta += f"• {e['titulo']}\n  {e['data']} às {e['hora']}\n\n"

        else:
            info = processar_ia(mensagem)

            if info['tipo'] == 'compromisso' and info.get('data') and info.get('hora'):
                eventos.append(info)
                resposta = f"✅ *Agendado!*\n\n📅 {info['titulo']}\n🕐 {info['data']} às {info['hora']}"
            else:
                resposta = f"✅ *Anotado!*\n\n📝 {info['titulo']}"

        enviar_whatsapp(remetente, resposta)
        return jsonify({'ok': True})

    except Exception as e:
        print(f"Erro: {e}")
        return jsonify({'error': str(e)})

@app.route('/')
def home():
    return f"✅ Secretária IA Online! | Eventos: {len(eventos)}"

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port)
