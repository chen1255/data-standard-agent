"""
内置数据标准样例。

提供可直接用于演示和比赛的行业标准定义。参赛者可通过 JSON 文件
扩展自己的标准，无需修改代码（见 registry.StandardRegistry.load）。
"""

from .models import DatasetStandard, FieldStandard, FieldType


def _customer_standard() -> DatasetStandard:
    """客户主数据标准：覆盖清洗/标准化竞赛中典型的脏数据场景。"""
    return DatasetStandard(
        name="客户主数据标准",
        version="1.2.0",
        description=(
            "适用于零售/金融场景下客户主数据的治理标准，覆盖姓名、手机号、"
            "身份证号、邮箱、性别、年龄段、城市、注册日期、消费金额、会员等级等字段。"
        ),
        fields=[
            FieldStandard(
                name="customer_id",
                type=FieldType.STRING,
                aliases=["客户编号", "客户ID", "客户id", "客户号", "id", "cust_id", "用户编号"],
                required=True,
                unique=True,
                pattern=r"^CUS-\d{6}$",
                description="客户唯一标识，格式 CUS-000001",
            ),
            FieldStandard(
                name="customer_name",
                type=FieldType.STRING,
                aliases=["姓名", "客户姓名", "客户名称", "name", "用户名"],
                required=True,
                pattern=r"^[\u4e00-\u9fa5A-Za-z·\s]{2,30}$",
                description="客户姓名，中文/英文，2-30字符",
            ),
            FieldStandard(
                name="phone",
                type=FieldType.PHONE,
                aliases=["手机号", "手机号码", "电话", "联系电话", "mobile", "tel"],
                required=True,
                unique=True,
                pattern=r"^1[3-9]\d{9}$",
                description="中国大陆11位手机号",
            ),
            FieldStandard(
                name="id_card",
                type=FieldType.ID_CARD,
                aliases=["身份证号", "身份证", "证件号", "idcard", "identity"],
                required=False,
                pattern=r"^\d{17}[\dXx]$",
                description="18位身份证号",
            ),
            FieldStandard(
                name="email",
                type=FieldType.EMAIL,
                aliases=["邮箱", "电子邮箱", "邮件", "mail"],
                required=False,
                pattern=r"^[\w.\-]+@[\w\-]+\.[A-Za-z]{2,}$",
                description="电子邮箱地址",
            ),
            FieldStandard(
                name="gender",
                type=FieldType.STRING,
                aliases=["性别", "gender", "sex"],
                required=False,
                enum_values=["男", "女", "未知"],
                description="性别，标准枚举：男/女/未知",
            ),
            FieldStandard(
                name="age",
                type=FieldType.INTEGER,
                aliases=["年龄", "age", "岁数"],
                required=False,
                min_value=0,
                max_value=120,
                description="年龄，0-120",
            ),
            FieldStandard(
                name="city",
                type=FieldType.STRING,
                aliases=["城市", "所在城市", "地区", "city", "城市名称"],
                required=False,
                enum_values=["北京", "上海", "广州", "深圳", "杭州", "成都", "其他"],
                description="所在城市标准枚举",
            ),
            FieldStandard(
                name="register_date",
                type=FieldType.DATE,
                aliases=["注册日期", "注册时间", "开户日期", "reg_date", "register"],
                required=False,
                date_format="%Y-%m-%d",
                description="注册日期，标准格式 YYYY-MM-DD",
            ),
            FieldStandard(
                name="consumption_amount",
                type=FieldType.CURRENCY,
                aliases=["消费金额", "消费额", "金额", "amount", "消费"],
                required=False,
                min_value=0,
                canonical_unit="元",
                unit_aliases={"万": 10000, "千": 1000, "k": 1000, "K": 1000, "$": 7.2, "美元": 7.2},
                description="累计消费金额，标准单位：元",
            ),
            FieldStandard(
                name="member_level",
                type=FieldType.STRING,
                aliases=["会员等级", "等级", "会员级别", "level", "vip"],
                required=False,
                enum_values=["普通", "银卡", "金卡", "钻石"],
                description="会员等级标准枚举",
            ),
        ],
    )


def _product_standard() -> DatasetStandard:
    """商品主数据标准（第二套内置标准，用于展示多标准支持）。"""
    return DatasetStandard(
        name="商品主数据标准",
        version="1.0.0",
        description="适用于零售商品主数据治理的标准。",
        fields=[
            FieldStandard(
                name="sku",
                type=FieldType.STRING,
                aliases=["商品编码", "SKU", "sku", "商品编号", "货号"],
                required=True,
                unique=True,
                pattern=r"^SKU-\d{8}$",
                description="商品唯一编码",
            ),
            FieldStandard(
                name="product_name",
                type=FieldType.STRING,
                aliases=["商品名称", "品名", "name", "商品"],
                required=True,
                description="商品名称",
            ),
            FieldStandard(
                name="category",
                type=FieldType.STRING,
                aliases=["类目", "分类", "商品类目", "category"],
                required=False,
                enum_values=["数码", "家电", "服饰", "食品", "家居", "其他"],
                description="商品类目标准枚举",
            ),
            FieldStandard(
                name="price",
                type=FieldType.CURRENCY,
                aliases=["价格", "售价", "单价", "price"],
                required=False,
                min_value=0,
                canonical_unit="元",
                description="商品售价，单位元",
            ),
            FieldStandard(
                name="stock",
                type=FieldType.INTEGER,
                aliases=["库存", "库存数量", "stock", "数量"],
                required=False,
                min_value=0,
                description="库存数量",
            ),
        ],
    )


BUILTIN_STANDARDS: dict[str, DatasetStandard] = {
    s.name: s for s in [_customer_standard(), _product_standard()]
}

DEFAULT_STANDARD_NAME = "客户主数据标准"
