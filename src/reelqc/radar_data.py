"""Original fictional fixtures; no third-party datasets are bundled."""
from copy import deepcopy

SURVEYS = [
    {"id":"synthetic-watch","name":"SYNTHETIC · 假想观看调查","market":"虚构市场 A",
     "metric":"演示数值（非真实统计）","date":"2026-12-01","source_url":"",
     "notes":"纯合成问卷演示；不是市场调查和制作依据。",
     "values":[("契约关系",62,"exact"),("悬疑惊悚",35,"exact"),("复仇逆袭",21,"exact")]},
    {"id":"synthetic-bound","name":"SYNTHETIC · 假想下界调查","market":"虚构市场 B",
     "metric":"虚构下界（不是精确百分比）","date":"2026-12-08","source_url":"",
     "notes":"仅演示区分下界与精确数值；不能当作真实数据。",
     "values":[("喜剧",55,"greater_than"),("隐藏身份",25,"greater_than")]},
]

def survey_data():
    return deepcopy(SURVEYS)

def synthetic_history_rows():
    """Two explicitly fictional same-scope snapshots for testing the delta function."""
    lists=[
        ("2026-12-01",[("S1","示例甲","Romance"),("S2","示例乙","Family"),("S3","示例丙","Romance|CEO"),("S4","示例丁","Fantasy")]),
        ("2026-12-08",[("S1","示例甲","Romance"),("S2","示例乙","Family|Revenge"),("S5","示例戊","Hidden Identity|Revenge"),("S6","示例己","Hidden Identity|Revenge")]),
    ]
    rows=[]
    for observed,items in lists:
        for i,(ident,title,tags) in enumerate(items,1):
            rows.append(dict(observed_date=observed,platform="SYNTHETIC",market="虚构演示市场",list_name="虚构 TOP4",
                        rank_kind="ranked_display",tag_basis="user",title_id=ident,title=title,position=str(i),tags=tags,
                        display_counter="",source_url="",tag_source_url=""))
    return rows
