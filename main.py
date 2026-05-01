import os
import json
from functools import wraps
from flask import Flask, request, jsonify, Response, render_template
from google.cloud import firestore
import google.auth
import google.auth.transport.requests
import requests

app = Flask(__name__, template_folder='templates')

# 配置
PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "my-attendance-app-1dd27")
LOCATION = "global"

# Dialogflow CX Agent ID (从 Chat Engine 创建时自动生成)
AGENT_ID = os.environ.get("DIALOGFLOW_AGENT_ID", "5980f202-fbb4-4bb2-a7ac-a09941ae4f3a")

# 初始化 Firestore
db = firestore.Client(project=PROJECT_ID)

# 获取 access token (用于调用 Dialogflow CX API)
def get_access_token():
    # 在 Cloud Run 中，使用默认的 Workload Identity
    credentials, project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    request = google.auth.transport.requests.Request()
    credentials.refresh(request)
    return credentials.token

# API Key 验证装饰器
def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-API-Key", "")
        if key != os.environ.get("SIGMA_API_KEY", "sigma-box-2026"):
            return jsonify({"error": "Unauthorized - Invalid or missing API Key"}), 401
        return f(*args, **kwargs)
    return decorated

@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "agent": "talk", "version": "2.0.0", "engine": "genai-app-builder"})

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    session_id = data.get("session_id", "default")
    message = data.get("message", "")
    
    # 获取会话历史
    session_ref = db.collection("sigma_sessions").document(session_id)
    session = session_ref.get()
    
    history = []
    if session.exists:
        history = session.to_dict().get("history", [])
    
    try:
        # 调用 Dialogflow CX Chat Engine (GenAI App Builder)
        token = get_access_token()
        agent_path = f"projects/{PROJECT_ID}/locations/{LOCATION}/agents/{AGENT_ID}"
        url = f"https://dialogflow.googleapis.com/v3/{agent_path}/sessions/{session_id}:detectIntent"
        
        payload = {
            "queryInput": {
                "text": {
                    "text": message
                },
                "languageCode": "zh-CN"
            }
        }
        
        response = requests.post(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        
        # 提取回复文本
        query_result = result.get("queryResult", {})
        response_messages = query_result.get("responseMessages", [])
        
        reply = ""
        for msg in response_messages:
            if msg.get("text", {}).get("text"):
                reply = msg["text"]["text"][0]
                break
        
        if not reply:
            # 尝试从 generative response 提取
            params = query_result.get("parameters", {})
            reply = params.get("$request.generative.response", "抱歉，我没有理解您的问题。")
        
        # 如果用户要求画图，直接生成 SVG
        if any(kw in message for kw in ["画", "图", "chart", "svg", "折线图", "柱状图", "饼图"]):
            reply = generate_chart(message)
            
    except Exception as e:
        reply = f"Error: {str(e)}"
    
    # 保存会话
    history.append({"user": message, "assistant": reply})
    session_ref.set({"history": history, "updated_at": firestore.SERVER_TIMESTAMP})
    
    return jsonify({
        "session_id": session_id,
        "reply": reply,
        "agent": "talk"
    })

def generate_chart(prompt):
    """生成 SVG 图表"""
    # 简单的 SVG 图表生成逻辑
    if "折线" in prompt or "趋势" in prompt or "line" in prompt.lower():
        return generate_line_chart()
    elif "柱状" in prompt or "bar" in prompt.lower():
        return generate_bar_chart()
    elif "饼" in prompt or "pie" in prompt.lower():
        return generate_pie_chart()
    else:
        return generate_line_chart()

def generate_line_chart():
    """生成折线图 SVG"""
    months = ["1月", "2月", "3月", "4月", "5月", "6月"]
    values = [120, 190, 150, 250, 220, 300]
    
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="500" height="300" viewBox="0 0 500 300">
        <rect width="500" height="300" fill="#f8f9fa" rx="10"/>
        <text x="250" y="30" text-anchor="middle" font-size="18" font-weight="bold" fill="#333">销售趋势图</text>
        
        <!-- 坐标轴 -->
        <line x1="50" y1="250" x2="450" y2="250" stroke="#333" stroke-width="2"/>
        <line x1="50" y1="50" x2="50" y2="250" stroke="#333" stroke-width="2"/>
        
        <!-- X轴标签 -->
        <text x="50" y="270" text-anchor="middle" font-size="12" fill="#666">1月</text>
        <text x="130" y="270" text-anchor="middle" font-size="12" fill="#666">2月</text>
        <text x="210" y="270" text-anchor="middle" font-size="12" fill="#666">3月</text>
        <text x="290" y="270" text-anchor="middle" font-size="12" fill="#666">4月</text>
        <text x="370" y="270" text-anchor="middle" font-size="12" fill="#666">5月</text>
        <text x="450" y="270" text-anchor="middle" font-size="12" fill="#666">6月</text>
        
        <!-- Y轴标签 -->
        <text x="40" y="250" text-anchor="end" font-size="12" fill="#666">0</text>
        <text x="40" y="200" text-anchor="end" font-size="12" fill="#666">100</text>
        <text x="40" y="150" text-anchor="end" font-size="12" fill="#666">200</text>
        <text x="40" y="100" text-anchor="end" font-size="12" fill="#666">300</text>
        <text x="40" y="50" text-anchor="end" font-size="12" fill="#666">400</text>
        
        <!-- 折线 -->
        <polyline points="50,190 130,130 210,160 290,100 370,120 450,70" 
                  fill="none" stroke="#667eea" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
        
        <!-- 数据点 -->
        <circle cx="50" cy="190" r="5" fill="#667eea"/>
        <circle cx="130" cy="130" r="5" fill="#667eea"/>
        <circle cx="210" cy="160" r="5" fill="#667eea"/>
        <circle cx="290" cy="100" r="5" fill="#667eea"/>
        <circle cx="370" cy="120" r="5" fill="#667eea"/>
        <circle cx="450" cy="70" r="5" fill="#667eea"/>
        
        <!-- 数值标签 -->
        <text x="50" y="180" text-anchor="middle" font-size="11" fill="#667eea" font-weight="bold">120</text>
        <text x="130" y="120" text-anchor="middle" font-size="11" fill="#667eea" font-weight="bold">190</text>
        <text x="210" y="150" text-anchor="middle" font-size="11" fill="#667eea" font-weight="bold">150</text>
        <text x="290" y="90" text-anchor="middle" font-size="11" fill="#667eea" font-weight="bold">250</text>
        <text x="370" y="110" text-anchor="middle" font-size="11" fill="#667eea" font-weight="bold">220</text>
        <text x="450" y="60" text-anchor="middle" font-size="11" fill="#667eea" font-weight="bold">300</text>
    </svg>"""
    return svg

def generate_bar_chart():
    """生成柱状图 SVG"""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="500" height="300" viewBox="0 0 500 300">
        <rect width="500" height="300" fill="#f8f9fa" rx="10"/>
        <text x="250" y="30" text-anchor="middle" font-size="18" font-weight="bold" fill="#333">月度销售额</text>
        
        <line x1="50" y1="250" x2="450" y2="250" stroke="#333" stroke-width="2"/>
        <line x1="50" y1="50" x2="50" y2="250" stroke="#333" stroke-width="2"/>
        
        <!-- 柱状图 -->
        <rect x="70" y="190" width="50" height="60" fill="#667eea" rx="5"/>
        <rect x="150" y="130" width="50" height="120" fill="#764ba2" rx="5"/>
        <rect x="230" y="160" width="50" height="90" fill="#667eea" rx="5"/>
        <rect x="310" y="100" width="50" height="150" fill="#764ba2" rx="5"/>
        <rect x="390" y="120" width="50" height="130" fill="#667eea" rx="5"/>
        
        <text x="95" y="270" text-anchor="middle" font-size="12" fill="#666">Q1</text>
        <text x="175" y="270" text-anchor="middle" font-size="12" fill="#666">Q2</text>
        <text x="255" y="270" text-anchor="middle" font-size="12" fill="#666">Q3</text>
        <text x="335" y="270" text-anchor="middle" font-size="12" fill="#666">Q4</text>
        <text x="415" y="270" text-anchor="middle" font-size="12" fill="#666">Q5</text>
    </svg>"""
    return svg

def generate_pie_chart():
    """生成饼图 SVG"""
    svg = """<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 400 300">
        <rect width="400" height="300" fill="#f8f9fa" rx="10"/>
        <text x="200" y="30" text-anchor="middle" font-size="18" font-weight="bold" fill="#333">市场份额分布</text>
        
        <!-- 饼图 -->
        <circle cx="200" cy="150" r="80" fill="#667eea"/>
        <path d="M 200 150 L 200 70 A 80 80 0 0 1 280 150 Z" fill="#764ba2"/>
        <path d="M 200 150 L 280 150 A 80 80 0 0 1 200 230 Z" fill="#f093fb"/>
        <path d="M 200 150 L 200 230 A 80 80 0 0 1 120 150 Z" fill="#f5576c"/>
        
        <!-- 图例 -->
        <rect x="300" y="100" width="15" height="15" fill="#667eea" rx="3"/>
        <text x="320" y="112" font-size="12" fill="#333">产品 A (40%)</text>
        
        <rect x="300" y="125" width="15" height="15" fill="#764ba2" rx="3"/>
        <text x="320" y="137" font-size="12" fill="#333">产品 B (25%)</text>
        
        <rect x="300" y="150" width="15" height="15" fill="#f093fb" rx="3"/>
        <text x="320" y="162" font-size="12" fill="#333">产品 C (20%)</text>
        
        <rect x="300" y="175" width="15" height="15" fill="#f5576c" rx="3"/>
        <text x="320" y="187" font-size="12" fill="#333">产品 D (15%)</text>
    </svg>"""
    return svg

@app.route("/chat/stream", methods=["POST"])
def chat_stream():
    data = request.json
    session_id = data.get("session_id", "default")
    message = data.get("message", "")
    
    def generate():
        try:
            # 调用 Dialogflow CX Chat Engine
            token = get_access_token()
            agent_path = f"projects/{PROJECT_ID}/locations/{LOCATION}/agents/{AGENT_ID}"
            url = f"https://dialogflow.googleapis.com/v3/{agent_path}/sessions/{session_id}:detectIntent"
            
            payload = {
                "queryInput": {
                    "text": {
                        "text": message
                    },
                    "languageCode": "zh-CN"
                }
            }
            
            response = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json"
                },
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            result = response.json()
            
            # 提取回复文本
            query_result = result.get("queryResult", {})
            response_messages = query_result.get("responseMessages", [])
            
            reply = ""
            for msg in response_messages:
                if msg.get("text", {}).get("text"):
                    reply = msg["text"]["text"][0]
                    break
            
            if not reply:
                params = query_result.get("parameters", {})
                reply = params.get("$request.generative.response", "抱歉，我没有理解您的问题。")
            
            # 模拟流式输出（Dialogflow 不支持真正的流式，我们分段发送）
            sentences = reply.split("。")
            for s in sentences:
                if s.strip():
                    yield f"data: {json.dumps({'text': s + '。'})}\n\n"
                    
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        
        yield f"data: {json.dumps({'done': True})}\n\n"
    
    return Response(generate(), mimetype="text/event-stream")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)
