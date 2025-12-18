import asyncio
import aiohttp
import json
import random
import zlib as _zlib
import time

TOKEN = ""
GATEWAY_URL = ""


msg_headers={
    "Authorization": TOKEN,
    "Accept-Language": "en-US",
    "X-Discord-Locale": "en-US",
    "X-Discord-Timezone": "Asia/Tokyo",
    "X-Debug-Options": "bugReporterEnabled",
    "User-Agent": "Discord-Android/252111;RNA",
    "Content-Type": "application/json",
    "Accept-Encoding": "gzip, deflate, br"
}
ws_headers={
    "Origin": "discord.com",
    "Upgrade": "websocket",
    "Connection": "Upgrade",
    "Sec-WebSocket-Version": "13",
    "Host": "gateway.discord.gg",
    "Accept-Encoding": "gzip, deflate, br",
    "User-Agent": "okhttp/4.9.2",
}

async def solve_onboarding(token:str,guild_id:str):
    client=aiohttp.ClientSession(headers=msg_headers)
    client.headers["Authorization"]=token
    user_data=await client.get("https://discord.com/api/v9/users/@me")
    user_data=await user_data.json()
    user_id=user_data["id"]
    onboarding = await client.get(f"https://discord.com/api/v9/guilds/{guild_id}/onboarding")
    onboarding = await onboarding.json()
    payload = {"guild_id":guild_id,"user_id":user_id,"onboarding_responses":[],"onboarding_prompts_seen":{},"onboarding_responses_seen":{}}
    timestamp = int(time.time()*1000)
    for prompt in onboarding["prompts"]:
        if prompt["in_onboarding"]:
            payload["onboarding_prompts_seen"][str(prompt["id"])] = timestamp
            for option in prompt["options"]:
                payload["onboarding_responses_seen"][str(option["id"])] = timestamp
            if prompt["required"]:
                if prompt["single_select"]:
                    option = random.choice(prompt["options"])
                    payload["onboarding_responses"].append(str(option["id"]))
                else:
                    for option in prompt["options"]:
                        payload["onboarding_responses"].append(str(option["id"]))

    await client.post(f"https://discord.com/api/v9/guilds/{guild_id}/onboarding-responses",json=payload)

async def solve_verification(token:str,guild_id:str,invite:str):
    client=aiohttp.ClientSession(headers=msg_headers)
    client.headers["Authorization"]=token
    rules=await client.get(f"https://discord.com/api/v9/guilds/{guild_id}/member-verification?with_guild=false&invite_code={invite}")
    rules=await rules.json()
    accept={
        "version": rules["version"],
        "form_fields": [
            {
            "field_type": rules["form_fields"][0]["field_type"],
            "label": rules["form_fields"][0]["label"],
            "description": rules["form_fields"][0]["description"],
            "automations": rules["form_fields"][0]["automations"],
            "required": rules["form_fields"][0]["required"],
            "values": rules["form_fields"][0]["values"],
            "response": True
            }
        ]
    }
    await client.put(f"https://discord.com/api/v9/guilds/{guild_id}/requests/@me",json=accept)

async def send_message(content:str,channel_id,mentions:bool=False,message_id:str=None,guild_id:str=None):
    session=aiohttp.ClientSession(headers=msg_headers)
    payload={
        "mobile_network_type":"wifi",
        "content":content,
        #"nonce":"1296855608003133440",
        "tts":False,
        "flags":0,
        "signal_strength":0
    }
    if message_id and guild_id:
        payload["message_reference"] = {
            "guild_id": guild_id,
            "channel_id": channel_id,
            "message_id": message_id
        }

        payload["allowed_mentions"] = {
            "parse": ["users", "roles", "everyone"],
            "replied_user": mentions
        }

    response=await session.post(f"https://discord.com/api/v9/channels/{channel_id}/messages",json=payload)
    await session.close()
    #print(response.text)

async def reactions(emoji:str,channel_id,message_id,delete:bool=False):
    session=aiohttp.ClientSession(headers=msg_headers)
    if delete:
        await session.delete(f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/0/%40me?location=Message%20Inline%20Button&burst=false")
    else:
        await session.put(f"https://discord.com/api/v9/channels/{channel_id}/messages/{message_id}/reactions/{emoji}/%40me?location=Message%20Reaction%20Picker&type=0")
    await session.close()

async def send_heartbeat(ws, heartbeat_interval):
    while True:
        await asyncio.sleep(heartbeat_interval/1000)
        await ws.send_json({'op': 1, 'd': int(time.time())})

async def connect_discord(zlib:_zlib):
    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(GATEWAY_URL,headers=ws_headers) as ws:
            await ws.send_json({
                "op": 2,
                "d": {
                    "token": TOKEN,
                    "properties": {
                    "os": "Android",
                    "browser": "Discord Android",
                    "device": "SCV38",
                    "system_locale": "en-US",
                    "client_version": "252.11 - rn",
                    "release_channel": "betaRelease",
                    "device_vendor_id": "99007911-5b02-40fd-aa15-838a77d3d0a7",
                    "design_id": 2,
                    "browser_user_agent": "",
                    "browser_version": "",
                    "os_version": "29",
                    "client_build_number": 252111,
                    "client_event_source": None
                    },
                    "capabilities": 30719,
                    "api_code_version": 1,
                    #"highest_last_message_id": "1296853576857157694",
                    #"private_channels_version": "1296841372837613669",
                    #"read_state_version": 617741,
                    "user_guild_settings_version": 1057,
                    "user_settings_version": 3642
                }
            })
            await ws.send_json({
                "op":3,
                "d":{
                    "status":"invisible",
                    "since":0,
                    "activities":[],
                    "afk":False
                }
            })

            async for activity in ws:
                try:
                    activity_data=json.loads(zlib.decompress(activity.data).decode("utf-8"))
                except _zlib.error:
                    continue
                if activity_data.get('op') == 10:
                    print(activity_data)
                    heartbeat_interval = activity_data['d']['heartbeat_interval']
                    asyncio.create_task(send_heartbeat(ws, heartbeat_interval))
                    continue
                if activity_data.get('op') == 0:
                    event = activity_data.get('t')
                    if event == 'READY':
                        user_id  = activity_data['d']['user']['id']
                if activity_data['t'] == 'MESSAGE_CREATE':#on_message
                    message_content=str(activity_data['d']['content'])
                    try:
                        guild_id=activity_data['d']['guild_id']
                    except:
                        guild_id=None
                    channel_id=activity_data['d']['channel_id']
                    message_id=activity_data['d']['id']
                    message_author_id=activity_data['d']['author']['id']

                if activity_data['t'] == 'GUILD_CREATE':
                    if activity_data['d']['properties']["latest_onboarding_question_id"]:
                        joined_guild_id=activity_data['d']['properties']['id']
                        session=aiohttp.ClientSession(headers=msg_headers)
                        onboarding = await session.get(f"https://discord.com/api/v9/guilds/{joined_guild_id}/onboarding")
                        onboarding = await onboarding.json()
                        payload = {"guild_id":str(joined_guild_id),"user_id":str(user_id),"onboarding_responses":[],"onboarding_prompts_seen":{},"onboarding_responses_seen":{}}
                        timestamp = int(time.time()*1000)
                        for prompt in onboarding["prompts"]:
                            if prompt["in_onboarding"]:
                                payload["onboarding_prompts_seen"][str(prompt["id"])] = timestamp
                                for option in prompt["options"]:
                                    payload["onboarding_responses_seen"][str(option["id"])] = timestamp
                                if prompt["required"]:
                                    if prompt["single_select"]:
                                        option = random.choice(prompt["options"])
                                        payload["onboarding_responses"].append(str(option["id"]))
                                    else:
                                        for option in prompt["options"]:
                                            payload["onboarding_responses"].append(str(option["id"]))

                        await session.post(f"https://discord.com/api/v9/guilds/{joined_guild_id}/onboarding-responses",json=payload)
                        await session.close()    
while True:
    try:
       asyncio.run(connect_discord(zlib=_zlib.decompressobj()))
       print("reconnecting...")
    except Exception as e:
        print(e)