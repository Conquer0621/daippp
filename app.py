from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
import json
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*")

# 在线用户列表
online_users = {}
# 聊天房间
chat_room = 'main_room'

# 读取配置文件
def read_config():
    with open('config.json', 'r', encoding='utf-8') as f:
        return json.load(f)

@app.route('/')
def index():
    config = read_config()
    return render_template('login.html', servers=config['servers'])

@app.route('/chat')
def chat():
    nickname = request.args.get('nickname')
    server = request.args.get('server')
    if not nickname or nickname in online_users:
        return render_template('login.html', servers=read_config()['servers'], error='昵称已存在或为空')
    return render_template('chat.html', nickname=nickname, server=server)

@socketio.on('connect')
def handle_connect():
    print('客户端已连接')

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    for nickname, user_sid in online_users.items():
        if user_sid == sid:
            del online_users[nickname]
            # 通知其他用户有用户离开
            emit('user_left', {'nickname': nickname}, room=chat_room)
            # 更新在线用户列表
            emit('update_users', list(online_users.keys()), room=chat_room)
            break

@socketio.on('join')
def handle_join(data):
    nickname = data['nickname']
    # 检查昵称是否已存在
    if nickname in online_users:
        emit('join_error', {'message': '昵称已存在'})
        return
    
    # 添加用户到在线列表
    online_users[nickname] = request.sid
    # 加入聊天室
    join_room(chat_room)
    
    # 通知其他用户有新用户加入
    emit('user_joined', {'nickname': nickname}, room=chat_room, include_self=False)
    # 向新用户发送欢迎消息
    emit('welcome', {'message': f'欢迎 {nickname} 加入聊天室！', 'users': list(online_users.keys())})
    # 更新在线用户列表
    emit('update_users', list(online_users.keys()), room=chat_room)

@socketio.on('send_message')
def handle_message(data):
    message = data['message']
    nickname = data['nickname']
    
    # 处理@命令
    if message.startswith('@'):
        parts = message.split(' ', 1)
        command = parts[0][1:].lower()
        content = parts[1] if len(parts) > 1 else ''
        
        if command == '川小农':
            # 简单的AI回复示例
            response = f"@{nickname} 我是川小农AI助手，这是一条自动回复。\n您说: {content}"
            emit('ai_response', {'message': response}, room=request.sid)
        elif command == '电影':
            # 电影播放链接处理
            emit('movie_link', {'nickname': nickname, 'url': content}, room=chat_room)
        else:
            # 普通@用户消息
            target = command
            # 发送给目标用户特殊通知
            if target in online_users:
                emit('at_message', {
                    'from': nickname,
                    'to': target,
                    'message': content
                }, room=online_users[target])
            # 同时发送给聊天室所有人，确保所有人都能看到
            emit('message', {
                'nickname': nickname,
                'message': message,
                'type': 'at_message'
            }, room=chat_room)
    else:
        # 普通消息
        emit('message', {
            'nickname': nickname,
            'message': message,
            'type': 'normal'
        }, room=chat_room)

@socketio.on('typing')
def handle_typing(data):
    nickname = data['nickname']
    emit('user_typing', {'nickname': nickname}, room=chat_room, include_self=False)

@socketio.on('stop_typing')
def handle_stop_typing(data):
    nickname = data['nickname']
    emit('user_stop_typing', {'nickname': nickname}, room=chat_room, include_self=False)

@app.route('/check_nickname')
def check_nickname():
    nickname = request.args.get('nickname')
    if nickname in online_users:
        return jsonify({'available': False})
    return jsonify({'available': True})

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)