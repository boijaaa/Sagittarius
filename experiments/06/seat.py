"""劇場の照会1行を集計式に変換する。対象や演算を決められない場合は None。"""
import re
import unicodedata


# 先に未販売の表現をまとめる。「売れ残り」を「売れた」とは数えない。
_UNSOLD = (r"未販売|未売却|未売|売れ残(?:り|った|っている|っていた)|売れ(?:なかった|ていない|ていなかった|てない|ずに残った)"
           r"|販売(?:され|し)(?:ていない|なかった|ていなかった)|空席|空き席|残席|残っている")
_SOLD = (r"販売(?:済み?|された|されている|されました|した|しました|した分)?"
         r"|売れ(?:ました|た|ている|ています|ていた|ていました)|売却(?:済み?|した|された)?|売った|売り上げた|購入された")
_SPLIT = r"それぞれ|各々|ずつ|各何|別々|内訳|別に|の別|ごと|毎に|分け|区分別|席種別|クロス|一覧表"
_SUM = r"合計|総計|合算|計何|合わせ|あわせ|併せ|足し|足す|加え|加算|追加|プラス|\+"
_UNIT = r"(?:席|件|枚|個)?"
_NUM = r"([0-9]{1,3})" + _UNIT
_OPS = {
    'GE': r"以上|を?下回らな(?:い|かった)|に?達し(?:た|ました|ている|ています)",
    'LE': r"以下|を?超えな(?:い|かった)|を?上回らな(?:い|かった)",
    'LT': r"未満|より(?:も)?少な(?:い|かった|く)|を?下回(?:る|った|ります|りました)|に?満たな(?:い|かった)|に?届かな(?:い|かった)",
    'GT': r"を?(?:超え|越え|上回)(?:る|た|った|ます|ります|ました|りました|ている|ています)|超|より(?:も)?多(?:い|かった|く)",
    'NE': r"と(?:は)?(?:異なる|異なります|違う|違います)|では(?:ない|ありません)",
    'EQ': r"ちょうど|丁度|ぴったり|と(?:同じ|等しい|一致)",
}
# 許可した語以外（例「前列」「当日」「得点」）を黙って読み飛ばさない。
_WORDS = re.compile(
    r"原記録|記録係|記録|劇場|台帳|実績|実際|正確|具体的|座席番号順|番号順|記録順|先頭|最初|順に|一覧表?|"
    r"公表|区間|範囲|該当|属しま|あたり|当たり|入(?:りま|る)|どの|どこ|どれ|どちら|いずれ|いくつ|いくら|何|"
    r"席種別?|種別|区分別?|種類|内訳|各々|各|それぞれ|別々|ずつ|分け|ごと|毎|クロス|集計|表|"
    r"すべて|全て|全部|全体|のみ|だけ|両方|うち|中|座席|状況|有無|別|分かる|合計|総計|合算|計|総|"
    r"合わせ|あわせ|併せ|足し|足す|加え|加算|追加|プラス|\+|数え|数|件|席|枚|個|値|分|"
    r"について|に対して|として|によると|および|及び|または|また|ある|ありま|存在しま|存在する|"
    r"確認|拝見|知りたい|教えて|示して|答えて|お願い|回答|提示|報告|提出|見せて|ください|下さい|"
    r"できます|できる|いただけます|もらえます|か否か|どうか|でした|です|でしょう|ます|する|され|した|"
    r"[PRSUのはがをともにでかやましなりくすらおごへさたるて,、/・()]"
)


def _normal(q):
    q = unicodedata.normalize('NFKC', q)
    if re.search(r'[a-zA-Z\r\n]', q):
        return ''
    q = re.sub(r'[\s「」『』【】*\x60]', '', q).strip('。?.')
    q = re.sub(r'^(?:記録係へ(?:の)?|照会(?:内容)?[:、]?|(?:販売)?(?:原)?記録(?:では|によると)[、,]?)+', '', q)
    # 公表形式の例示だけを落とす。任意の括弧内の条件は消さない。
    if '区間' in q:
        q = re.sub(r'\(例?:?0[〜~-]19席?(?:[、,]20[〜~-]39席?)?[、,.]*(?:など)?\)', '', q)
        q = q.replace('20席刻み', '')
    q = re.sub(r'[。?](?:正確|具体的)な(?:席数|件数|数)を(?:教えて|示して)ください$', '', q)
    q = re.sub(r'[。?]?(?:はい[・/、]いいえ)で(?:答えて|回答して)ください$', '', q)
    q = re.sub(r'(?:販売状況|売れたかどうか)(?:は|を)(?:問いません|問わず)', '', q)
    q = re.sub(r'販売(?:の)?(?:有無|状況)', '状況', q)
    q = re.sub(r'特別席?', 'P', q)
    q = re.sub(r'通常席?|一般席', 'R', q)
    q = re.sub(_UNSOLD, 'U', q)
    q = re.sub(_SOLD, 'S', q)
    # 「売上」は金額と紛れるため、明示的に席数を尋ねたときだけ扱う。
    q = re.sub(r'売(?:り)?上(?:げ)?(?=は?何席|席数)', 'S', q)
    # 案件に記載された母数。「20席ですか」「86席以上」などは消さない。
    q = re.sub(r'(?<=P)(?:20席(?=の|について|[、,(])|\(全?20席\))|(?<=R)(?:80席(?=の|について|[、,(])|\(全?80席\))', '', q)
    q = re.sub(r'(?:合計|計|全)?86席(?=の(?:うち|中|内訳|席種)|中|について|[、,])', 'S', q)
    q = q.replace('SS', 'S')
    return q


def _targets(q):
    classes = set(re.findall('[PR]', q))
    states = set(re.findall('[SU]', q))
    by_type = re.search(r'席種(?:別|ごと|毎)|各席種|席の種類別|種別', q)
    separate = by_type or re.search(_SPLIT, q)
    total = re.search(_SUM, q)
    if not classes and (by_type or '内訳' in q or total):
        classes = {'R', 'P'}
    if '状況' in q and not states and separate:
        states = {'S', 'U'}
    if len(classes) == 2 and len(states) == 2:
        # 「通常席の販売と特別席の未販売」は4区分の表ではない。
        parts = re.split('と[、,]?|・|、|/|,|及び|および', q)
        cells = [re.findall('[PR]', part) + re.findall('[SU]', part) for part in parts]
        if all(len(c) == 2 and c[0] in 'PR' and c[1] in 'SU' for c in cells):
            labels = list(dict.fromkeys(''.join(c) for c in cells))
            if len(labels) == 4 and not total:
                return 'TABLE', 'ALL'
            if len(labels) == 2 and bool(total) != bool(separate):
                return ('SPLIT' if separate else 'COUNT'), '+'.join(labels)
        both = re.search(r'[SU](?:席?数)?(?:と|・|、|/|,|別|及び|および)[SU]', q)
        if separate and not total and ('状況' in q or both):
            return 'TABLE', 'ALL'
        return None
    if not classes or not states:
        return None
    if len(classes) == len(states) == 1:
        if separate:
            return None
        return 'COUNT', next(iter(classes)) + next(iter(states))
    if bool(total) == bool(separate):
        return None
    labels = [c + s for c in 'RP' if c in classes for s in 'SU' if s in states]
    return ('SPLIT' if separate else 'COUNT'), '+'.join(labels)


def _offset(q):
    """別の席種から、必ず確保できる件数だけ加算を許す。"""
    # 特別席の販売は最低6席、通常席は最低66席。未販売席は0もありうる。
    minimum = {'P': 20, 'R': 80, 'PS': 6, 'RS': 66}
    pair = re.search(r'[PR][^PR]*?(と|に|へ|、|,|\+)[^PR]*[PR]', q)
    if not pair or re.search(_SPLIT, q) or len(re.findall('[PR]', q)) != 2:
        return None
    base, pad = q[:pair.start(1)], q[pair.end(1):]
    if re.search(r'\d', base):
        base, pad = pad, base
    num = re.search(_NUM, pad)
    target = _targets(base)
    if not num or not target or len(target[1]) != 2 or _WORDS.sub('', re.sub(_NUM, '', q)):
        return None
    c = re.search('[PR]', pad).group()
    states = set(re.findall('[SU]', pad))
    label = c + ''.join(sorted(states))
    n = int(num[1])
    if c != target[1][0] and 0 < n <= minimum.get(label, 0):
        return f'COUNT {target[1]} {n}'


def _comparison(q):
    """比較の語を取り出す。三択は各区間が連続するときだけ受け付ける。"""
    parts = []
    def read(m):
        op = next((name for name in _OPS if m[name]), 'EQ')
        parts.append((op, int(m[1])))
        return ''
    alternatives = '|'.join(f'(?P<{k}>{pat})' for k, pat in _OPS.items())
    rest = re.sub(_NUM + '(?:' + alternatives + ')?', read, q)
    if len(parts) == 3 and not _WORDS.sub('', re.sub('ちょうど|丁度|ぴったり', '', rest)):
        equal = [n for op, n in parts if op == 'EQ']
        if len(equal) == 1:
            n = equal[0]
            if (('LT', n) in parts or ('LE', n-1) in parts) and (('GT', n) in parts or ('GE', n+1) in parts):
                return 'CMP', n
    if len(parts) != 1:
        return None
    op, n = parts[0]
    if op in ('LT', 'GT') and re.search(r'同じ|等しい|ちょうど', rest):
        opposite = '多い|超|上回る' if op == 'LT' else '少ない|未満|下回る'
        if not re.search(opposite, rest):
            return None
        rest = re.sub('同じ|等しい|ちょうど|それより|' + opposite, '', rest)
        op = 'CMP'
    elif op == 'EQ':
        if '少なくとも' in rest:
            op, rest = 'GE', rest.replace('少なくとも', '')
        elif '多くとも' in rest:
            op, rest = 'LE', rest.replace('多くとも', '')
        elif not re.search(r'ちょうど|丁度|ぴったり|同じ|等しい|一致|ですか|でしたか|でしょうか|[席件枚SU]か', q):
            return None
        rest = re.sub('ちょうど|丁度|ぴったり', '', rest)
    if not _WORDS.sub('', rest) and '何' not in rest:
        return op, n


def interpret(q: str) -> str | None:
    if not q or len(q) > 600:
        return None
    q = _normal(q)
    if not q or re.search(r'\d{4}|[。?]', q):
        return None
    if not re.search(r'\d', q):
        target = _targets(q)
        if not target or _WORDS.sub('', q) or 'または' in q:
            return None
        if not re.search(r'数|何|一覧|記録|区間|範囲|内訳|いくつ|いくら', q):
            if target[0] == 'COUNT' and re.search(r'存在|あります|あるか', q):
                return f'GE {target[1]} 1'
            if re.search(r'[SU]か$', q):
                return None
        return f'{target[0]} {target[1]} 0'
    # 「AとBの合計は15席か」は比較。「AにBの先頭15席を加える」は加算。
    if re.search(r'足し|足す|加え|加算|追加|プラス|\+|\d[^0-9]*(?:' + _SUM + ')', q):
        if len(re.findall(r'\d+', q)) == 1:
            return _offset(q)
        return None
    target = _targets(q)
    if not target or target[0] != 'COUNT':
        return None
    mask = target[1]
    ordinal = re.search(r'([0-9]+)(?:席|件|番)目', q)
    if ordinal:
        before, after = q[:ordinal.start()], q[ordinal.end():]
        if (int(ordinal[1]) > 0 and re.search(r'存在|ありま|ある', after)
                and not _WORDS.sub('', before + after) and '番号' not in before
                and (re.search('[SU]', before) or re.match('の[SU]', after))):
            return f'GE {mask} {int(ordinal[1])}'
        return None
    omit = re.search(r'(?:先頭|最初)(?:の|から)?' + _NUM + r'を?(?:除い(?:た|て)|除く|除外し(?:た|て))', q)
    if omit:
        rest = (q[:omit.start()] + q[omit.end():]).replace('残り', '')
        if not _WORDS.sub('', rest):
            return f'COUNT {mask} {-int(omit[1])}'
        return None
    comparison = _comparison(q)
    if comparison:
        return f'{comparison[0]} {mask} {comparison[1]}'
    return None
