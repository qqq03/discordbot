import discord
from discord.ext import commands
import random
import asyncio

# -------------------------------------------------------------------
# [설정 필요] 봇 토큰을 아래 변수에 입력하세요.
# 보안을 위해 실제 배포 시에는 환경 변수(.env) 등을 사용하는 것이 좋습니다.
TOKEN = "토큰임"
# -------------------------------------------------------------------

# 봇 설정 (접두사는 '!' 사용)
intents = discord.Intents.default()
intents.message_content = True # 메시지 내용 읽기 권한 필요
bot = commands.Bot(command_prefix='!', intents=intents)

# 게임 데이터 (주제 및 단어 리스트)
WORDS_DATA = {
    "과일": ["사과", "바나나", "포도", "수박", "딸기", "참외", "키위", "복숭아", "파인애플", "오렌지"],
    "직업": ["의사", "변호사", "개발자", "요리사", "경찰", "소방관", "선생님", "가수", "배우", "운동선수"],
    "동물": ["사자", "호랑이", "코끼리", "기린", "펭귄", "강아지", "고양이", "토끼", "다람쥐", "판다"],
    "가전제품": ["냉장고", "세탁기", "에어컨", "청소기", "컴퓨터", "텔레비전", "전자레인지", "드라이기"],
    "음식": ["김치찌개", "된장찌개", "피자", "치킨", "햄버거", "짜장면", "라면", "삼겹살", "떡볶이"]
}

# 바보 게임용 데이터 (비슷한 단어 쌍: [일반 단어, 바보 단어])
BABO_WORDS_DATA = {
    "음식": [
        ["짜장면", "짬뽕"], ["피자", "파스타"], ["김치찌개", "된장찌개"],
        ["치킨", "피자"], ["떡볶이", "순대"], ["삼겹살", "목살"],
        ["라면", "우동"], ["냉면", "비빔면"], ["햄버거", "샌드위치"]
    ],
    "동물": [
        ["강아지", "고양이"], ["사자", "호랑이"], ["펭귄", "북극곰"],
        ["토끼", "햄스터"], ["독수리", "매"], ["돌고래", "고래"],
        ["코끼리", "하마"], ["원숭이", "침팬지"], ["여우", "늑대"]
    ],
    "과일": [
        ["사과", "배"], ["포도", "자두"], ["수박", "참외"],
        ["바나나", "파인애플"], ["딸기", "체리"], ["복숭아", "자두"],
        ["오렌지", "귤"], ["망고", "파파야"], ["키위", "참다래"]
    ],
    "장소": [
        ["학교", "학원"], ["병원", "약국"], ["마트", "편의점"],
        ["공원", "놀이터"], ["도서관", "서점"], ["영화관", "극장"],
        ["카페", "찻집"], ["은행", "우체국"], ["공항", "항구"]
    ],
    "직업": [
        ["의사", "간호사"], ["경찰", "소방관"], ["변호사", "판사"],
        ["가수", "배우"], ["요리사", "제빵사"], ["교사", "교수"],
        ["개발자", "디자이너"], ["기자", "작가"], ["군인", "경비원"]
    ]
}

# 서버별 게임 상태를 저장할 클래스
class GameSession:
    def __init__(self):
        self.is_playing = False
        self.players = []          # 참여자 목록 (Member 객체)
        self.liar = None           # 라이어 (Member 객체)
        self.babo = None           # 바보 (Member 객체)
        self.keyword = ""          # 제시어
        self.babo_keyword = ""     # 바보에게 주는 다른 단어
        self.category = ""         # 주제
        self.votes = {}            # 투표 현황 {voter_id: target_id}
        self.phase = "waiting"     # waiting, discussing, voting, guessing, babo_voting
        self.scores = {}           # 점수판 (확장용)

# 전역 게임 상태 딕셔너리 (Guild ID -> GameSession)
games = {}

def get_game(guild_id):
    if guild_id not in games:
        games[guild_id] = GameSession()
    return games[guild_id]

@bot.event
async def on_ready():
    print(f'{bot.user}로 로그인되었습니다!')
    print('준비 완료. !명령어 를 통해 사용법을 확인하세요.')

@bot.command(name="라이어게임")
async def help_command(ctx):
    embed = discord.Embed(
        title="🎮 미니게임 봇", 
        description="친구들과 함께 즐기는 수다 추리 게임!",
        color=0x5865F2
    )
    embed.set_thumbnail(url="https://em-content.zobj.net/source/twitter/376/game-die_1f3b2.png")
    
    embed.add_field(
        name="━━━━━ 🙋‍♂️ 공통 명령어 ━━━━━", 
        value="```\n!참가    │ 게임에 참가합니다\n!나가기  │ 참가를 취소합니다\n!참가자  │ 현재 대기자 확인\n!종료    │ 게임 강제 종료\n```", 
        inline=False
    )
    
    embed.add_field(
        name="\n━━━━━ 🤥 라이어 게임 ━━━━━", 
        value="**한 명만 단어를 모릅니다!**\n\n"
              "📌 `!라이어시작` - 게임 시작 (3명 이상)\n"
              "🗳️ `!투표 @유저` - 라이어 지목\n"
              "💡 `!정답 [단어]` - 라이어 역전 기회", 
        inline=False
    )
    
    embed.add_field(
        name="\n━━━━━ 🤪 바보 게임 ━━━━━", 
        value="**한 명만 다른 단어를 받습니다!**\n\n"
              "📌 `!바보시작` - 게임 시작 (3명 이상)\n"
              "🗳️ `!바보투표 @유저` - 바보 지목", 
        inline=False
    )
    
    embed.set_footer(text="💡 Tip: !명령어 로 간단한 명령어 목록을 볼 수 있어요!")
    await ctx.send(embed=embed)

@bot.command(name="참가")
async def join_game(ctx):
    game = get_game(ctx.guild.id)
    if game.is_playing:
        await ctx.send("이미 게임이 진행 중입니다. 끝날 때까지 기다려주세요.")
        return

    if ctx.author in game.players:
        await ctx.send(f"{ctx.author.mention}님은 이미 참가하셨습니다.")
        return

    game.players.append(ctx.author)
    await ctx.send(f"{ctx.author.mention}님이 참가하셨습니다. (현재 인원: {len(game.players)}명)")

@bot.command(name="나가기")
async def leave_game(ctx):
    game = get_game(ctx.guild.id)
    if game.is_playing:
        await ctx.send("게임 진행 중에는 나갈 수 없습니다.")
        return

    if ctx.author in game.players:
        game.players.remove(ctx.author)
        await ctx.send(f"{ctx.author.mention}님이 참가를 취소하셨습니다. (현재 인원: {len(game.players)}명)")
    else:
        await ctx.send("참가하지 않으셨습니다.")

@bot.command(name="참가자")
async def check_players(ctx):
    game = get_game(ctx.guild.id)
    if not game.players:
        await ctx.send("현재 참가자가 없습니다.")
        return
    
    player_names = ", ".join([p.display_name for p in game.players])
    await ctx.send(f"📋 현재 대기실 인원 ({len(game.players)}명): {player_names}")

@bot.command(name="라이어시작")
async def start_liar_game(ctx):
    game = get_game(ctx.guild.id)
    if game.is_playing:
        await ctx.send("이미 게임이 진행 중입니다.")
        return

    if len(game.players) < 3:
        await ctx.send("라이어 게임을 하려면 최소 3명의 플레이어가 필요합니다.")
        return

    # 게임 초기화
    game.is_playing = True
    game.phase = "discussing"
    game.votes = {}
    
    # 역할 및 단어 선정
    game.liar = random.choice(game.players)
    game.category = random.choice(list(WORDS_DATA.keys()))
    game.keyword = random.choice(WORDS_DATA[game.category])

    # DM 전송
    try:
        for player in game.players:
            if player == game.liar:
                await player.send(f"🤫 당신은 **라이어**입니다! 주제는 **[{game.category}]**입니다. 정체를 들키지 않게 연기하세요.")
            else:
                await player.send(f"🧑‍🌾 당신은 **시민**입니다. 주제: **[{game.category}]**, 제시어: **[{game.keyword}]**")
        
        await ctx.send(f"📢 게임이 시작되었습니다!\n주제는 **{game.category}**입니다.\n순서대로 설명을 진행하고, 라이어가 누구인지 추리해보세요.\n충분한 토론 후 `!투표 @유저` 명령어로 투표해주세요.")
    
    except discord.Forbidden:
        game.is_playing = False
        await ctx.send("❌ 봇이 유저에게 DM을 보낼 수 없습니다. 서버 설정에서 '서버 멤버가 보내는 개인 메시지 허용'을 켜주세요.")

@bot.command(name="바보시작")
async def start_babo_game(ctx):
    game = get_game(ctx.guild.id)
    if game.is_playing:
        await ctx.send("이미 게임이 진행 중입니다.")
        return

    if len(game.players) < 3:
        await ctx.send("바보 게임을 하려면 최소 3명의 플레이어가 필요합니다.")
        return

    # 게임 초기화
    game.is_playing = True
    game.phase = "babo_voting"
    game.votes = {}
    
    # 바보 및 단어 선정
    game.babo = random.choice(game.players)
    game.category = random.choice(list(BABO_WORDS_DATA.keys()))
    word_pair = random.choice(BABO_WORDS_DATA[game.category])
    game.keyword = word_pair[0]       # 일반인들에게 주는 단어
    game.babo_keyword = word_pair[1]  # 바보에게 주는 다른 단어

    # DM 전송
    try:
        for player in game.players:
            if player == game.babo:
                await player.send(f"🎲 주제: **[{game.category}]**, 제시어: **[{game.babo_keyword}]**\n\n(당신이 바보일 수도 있고 아닐 수도 있어요!)")
            else:
                await player.send(f"🎲 주제: **[{game.category}]**, 제시어: **[{game.keyword}]**\n\n(당신이 바보일 수도 있고 아닐 수도 있어요!)")
        
        await ctx.send(f"📢 **바보 게임**이 시작되었습니다!\n주제는 **{game.category}**입니다.\n\n🎯 **규칙**: 한 명에게만 다른 단어가 주어집니다!\n순서대로 설명을 하면서 '바보'가 누군지 찾아보세요.\n토론 후 `!바보투표 @유저` 명령어로 투표해주세요.")
    
    except discord.Forbidden:
        game.is_playing = False
        game.phase = "waiting"
        await ctx.send("❌ 봇이 유저에게 DM을 보낼 수 없습니다. 서버 설정에서 '서버 멤버가 보내는 개인 메시지 허용'을 켜주세요.")

@bot.command(name="투표")
async def vote(ctx, target: discord.Member):
    game = get_game(ctx.guild.id)
    
    if not game.is_playing or game.phase != "discussing":
        await ctx.send("현재 투표할 수 있는 상태가 아닙니다.")
        return
    
    if ctx.author not in game.players:
        await ctx.send("게임에 참가하지 않은 분은 투표할 수 없습니다.")
        return
    
    if target not in game.players:
        await ctx.send("해당 유저는 게임에 참가하지 않았습니다.")
        return
    
    if ctx.author.id in game.votes:
        await ctx.send(f"{ctx.author.mention}님은 이미 투표하셨습니다.")
        return
    
    game.votes[ctx.author.id] = target.id
    await ctx.send(f"✅ {ctx.author.display_name}님이 {target.display_name}님을 지목하셨습니다. ({len(game.votes)}/{len(game.players)})")
    
    # 모두 투표했는지 확인
    if len(game.votes) == len(game.players):
        await process_vote_result(ctx)

@bot.command(name="바보투표")
async def babo_vote(ctx, target: discord.Member):
    game = get_game(ctx.guild.id)
    
    if not game.is_playing or game.phase != "babo_voting":
        await ctx.send("현재 바보 투표를 할 수 있는 상태가 아닙니다.")
        return
    
    if ctx.author not in game.players:
        await ctx.send("게임에 참가하지 않은 분은 투표할 수 없습니다.")
        return
    
    if target not in game.players:
        await ctx.send("해당 유저는 게임에 참가하지 않았습니다.")
        return
    
    if ctx.author.id in game.votes:
        await ctx.send(f"{ctx.author.mention}님은 이미 투표하셨습니다.")
        return
    
    game.votes[ctx.author.id] = target.id
    await ctx.send(f"✅ {ctx.author.display_name}님이 {target.display_name}님을 지목하셨습니다. ({len(game.votes)}/{len(game.players)})")
    
    # 모두 투표했는지 확인
    if len(game.votes) == len(game.players):
        await process_babo_vote_result(ctx)

async def process_babo_vote_result(ctx):
    game = get_game(ctx.guild.id)
    
    # 투표 집계
    vote_count = {}
    for voter_id, target_id in game.votes.items():
        vote_count[target_id] = vote_count.get(target_id, 0) + 1
    
    # 최다 득표자 찾기
    max_votes = max(vote_count.values())
    top_voted = [uid for uid, count in vote_count.items() if count == max_votes]
    
    # 투표 결과 출력
    result_text = "\n".join([f"{bot.get_user(uid).display_name}: {count}표" for uid, count in vote_count.items()])
    await ctx.send(f"📊 **투표 결과**\n{result_text}")
    
    # 동점자가 있으면 재투표
    if len(top_voted) > 1:
        await ctx.send("⚠️ 동점입니다! 추가 토론 후 다시 투표해주세요.")
        game.votes = {}
        return
    
    chosen_id = top_voted[0]
    chosen_player = bot.get_user(chosen_id)
    
    await ctx.send(f"🎯 **{chosen_player.display_name}**님이 가장 많은 표를 받았습니다!")
    
    # 바보 판별
    if chosen_id == game.babo.id:
        await ctx.send(f"🎉 **정답!** {chosen_player.display_name}님이 바보였습니다!\n\n일반인 단어: **{game.keyword}**\n바보 단어: **{game.babo_keyword}**\n\n🏆 **일반인팀 승리!**")
    else:
        await ctx.send(f"❌ **오답!** {chosen_player.display_name}님은 바보가 아니었습니다!\n실제 바보는 **{game.babo.display_name}**님이었습니다!\n\n일반인 단어: **{game.keyword}**\n바보 단어: **{game.babo_keyword}**\n\n🏆 **바보 승리!**")
    
    # 게임 종료 및 초기화
    game.is_playing = False
    game.phase = "waiting"
    game.babo = None
    game.keyword = ""
    game.babo_keyword = ""
    game.category = ""
    game.votes = {}
    game.players = []

async def process_vote_result(ctx):
    game = get_game(ctx.guild.id)
    
    # 투표 집계
    vote_count = {}
    for voter_id, target_id in game.votes.items():
        vote_count[target_id] = vote_count.get(target_id, 0) + 1
    
    # 최다 득표자 찾기
    max_votes = max(vote_count.values())
    top_voted = [uid for uid, count in vote_count.items() if count == max_votes]
    
    # 투표 결과 출력
    result_text = "\n".join([f"{bot.get_user(uid).display_name}: {count}표" for uid, count in vote_count.items()])
    await ctx.send(f"📊 **투표 결과**\n{result_text}")
    
    # 동점자가 있으면 재투표 유도 (간단히 첫 번째 사람으로 처리)
    if len(top_voted) > 1:
        await ctx.send("⚠️ 동점입니다! 추가 토론 후 다시 투표해주세요.")
        game.votes = {}
        return
    
    chosen_id = top_voted[0]
    chosen_player = bot.get_user(chosen_id)
    
    await ctx.send(f"🎯 **{chosen_player.display_name}**님이 가장 많은 표를 받았습니다!")
    
    # 라이어 판별
    if chosen_id == game.liar.id:
        game.phase = "guessing"
        await ctx.send(f"🤥 **{chosen_player.display_name}님은 라이어였습니다!**\n\n라이어에게 역전 기회가 주어집니다!\n{game.liar.mention}님, `!정답 [단어]` 명령어로 제시어를 맞춰보세요! (30초)")
        
        def check(m):
            return m.author == game.liar and m.content.startswith("!정답")
        
        try:
            msg = await bot.wait_for('message', check=check, timeout=30.0)
            guess = msg.content.replace("!정답", "").strip()
            
            if guess == game.keyword:
                await ctx.send(f"😱 **라이어의 역전 성공!** 제시어 **{game.keyword}**를 맞췄습니다!\n🏆 라이어 **{game.liar.display_name}**의 승리!")
            else:
                await ctx.send(f"❌ 틀렸습니다! 제시어는 **{game.keyword}**였습니다.\n🏆 **시민팀 승리!**")
        
        except asyncio.TimeoutError:
            await ctx.send(f"⏰ 시간 초과! 제시어는 **{game.keyword}**였습니다.\n🏆 **시민팀 승리!**")
    
    else:
        await ctx.send(f"😇 **{chosen_player.display_name}님은 라이어가 아니었습니다!**\n실제 라이어는 **{game.liar.display_name}**님이었습니다!\n🏆 **라이어 승리!** 제시어는 **{game.keyword}**였습니다.")
    
    # 게임 종료 및 초기화
    game.is_playing = False
    game.phase = "waiting"
    game.liar = None
    game.keyword = ""
    game.category = ""
    game.votes = {}
    game.players = []

@bot.command(name="정답")
async def guess_keyword(ctx, *, guess: str = None):
    game = get_game(ctx.guild.id)
    
    if game.phase != "guessing":
        await ctx.send("현재 정답을 맞출 수 있는 상태가 아닙니다.")
        return
    
    if ctx.author != game.liar:
        await ctx.send("라이어만 정답을 맞출 수 있습니다.")
        return
    
    # 이 명령어는 process_vote_result에서 wait_for로 처리되므로 여기서는 안내만
    if guess is None:
        await ctx.send("사용법: `!정답 [단어]`")

@bot.command(name="종료")
async def end_game(ctx):
    game = get_game(ctx.guild.id)
    
    if not game.is_playing and not game.players:
        await ctx.send("진행 중인 게임이 없습니다.")
        return
    
    # 게임 강제 종료 및 초기화
    if game.is_playing:
        if game.phase == "discussing" or game.phase == "guessing":
            await ctx.send(f"🛑 **라이어 게임** 강제 종료!\n라이어: {game.liar.display_name}\n제시어: {game.keyword}")
        elif game.phase == "babo_voting":
            await ctx.send(f"🛑 **바보 게임** 강제 종료!\n바보: {game.babo.display_name}\n일반 단어: {game.keyword}\n바보 단어: {game.babo_keyword}")
        else:
            await ctx.send("🛑 게임이 강제 종료되었습니다.")
    else:
        await ctx.send("🛑 대기 중인 게임이 취소되었습니다.")
    
    game.is_playing = False
    game.phase = "waiting"
    game.players = []
    game.liar = None
    game.babo = None
    game.keyword = ""
    game.babo_keyword = ""
    game.category = ""
    game.votes = {}
    game.scores = {}

@bot.command(name="명령어")
async def commands_help(ctx):
    embed = discord.Embed(
        title="📜 명령어 목록", 
        description="`!라이어게임` 으로 자세한 설명을 볼 수 있어요!",
        color=0xFEE75C
    )
    
    embed.add_field(
        name="🙋 참가 관련", 
        value="""
`!참가` 참가하기
`!나가기` 나가기
`!참가자` 목록 확인
""", 
        inline=True
    )
    
    embed.add_field(
        name="🤥 라이어", 
        value="""
`!라이어시작` 시작
`!투표 @` 투표
`!정답 OO` 역전
""", 
        inline=True
    )
    
    embed.add_field(
        name="🤪 바보", 
        value="""
`!바보시작` 시작
`!바보투표 @` 투표
​
""", 
        inline=True
    )
    
    embed.add_field(
        name="🛠️ 기타", 
        value="`!종료` 게임 강제 종료", 
        inline=False
    )
    
    await ctx.send(embed=embed)

# 봇 실행
bot.run(TOKEN)