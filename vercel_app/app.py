import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from inference import recommend

ROOT = Path(__file__).parent
app = Flask(__name__,static_folder='public',static_url_path='')
app.config['MAX_CONTENT_LENGTH'] = 16384

@app.get('/')
def index():
    return send_from_directory(ROOT/'public','index.html')

@app.get('/api/health')
def health():
    return jsonify(status='ok',runtime='numpy',model='t20')

@app.post('/api/predict')
def prediction():
    try:
        payload=request.get_json()
        return jsonify(recommend(payload))
    except (ValueError, TypeError, OverflowError) as error:
        return jsonify(error=str(error)),400

@app.after_request
def headers(response):
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    if request.path.startswith('/api/'):
        response.headers['Cache-Control']='no-store'
    return response

if __name__ == '__main__':
    app.run(host='127.0.0.1',port=5050)
