#!/usr/bin/env python3
"""
blog_build.py — 블로그 정적 페이지 빌더

동작:
  blog_post/*.md 원고를 읽어 blog/<slug>.html 로 변환하고,
  blog/index.html(목록)과 rss.xml(최신 글 피드)을 자동 재생성합니다.

  slug, category, CTA 등 매핑은 아래 POSTS 딕셔너리에서 관리합니다.
  customHtml=True 인 글은 HTML을 덮어쓰지 않고 목록에만 등록됩니다.

사용법:
  python3 build/blog_build.py
"""

import re
import sys
import json
from html import escape as html_escape
from pathlib import Path

from site_html import SiteHTML

ROOT = Path(__file__).resolve().parent.parent
POST_DIR = ROOT / "blog_post"
OUT_DIR = ROOT / "blog"
INDEX_PATH = OUT_DIR / "index.html"
RELATED_POSTS_PATH = ROOT / "build" / "blog_related_posts.json"
GENERATED_RELATED = re.compile(
    r'^    <div class="related-articles related-posts">\n'
    r'      <h2>함께 읽으면 좋은 글</h2>\n'
    r'(?:      <a class="related-card" href="/blog/[a-z0-9-]+\.html">[^\n]+</a>\n|'
    r'      <a href="/blog/[a-z0-9-]+\.html">[^<]+</a>\n'
    r'      <p>[^<]+</p>\n){1,3}    </div>\n', re.MULTILINE
)

BLOG_TOPICS = (
    ("year-end", "연말정산: 카드·가족·월세", (
        ("credit-card-deduction-25-percent", "신용카드 소득공제 25% 계산"),
        ("cash-receipt-phone-registration", "현금영수증 번호 등록과 조회 누락"),
        ("dual-income-year-end-deductions", "맞벌이 부부 공제 배분"),
        ("monthly-rent-tax-credit-8m-refund", "월세 세액공제 기본 조건"),
        ("weekend-couple-rent-tax-credit", "주말부부 두 집의 월세 공제"),
        ("gohyang-donation-tax-credit", "고향사랑기부금과 세액공제"),
    )),
    ("pension-investing", "연금·투자: 납입과 해지, 주식 손익", (
        ("pension-loss-tax-credit", "손실 난 연금저축의 세액공제"),
        ("pension-savings-withdrawal-tax", "연금저축 해지 시 과세 대상"),
        ("isa-maturity-renewal-rejoin", "ISA 만기 연장과 해지 비교"),
        ("foreign-stock-loss-netting", "해외주식 손익통산과 평가손실"),
    )),
    ("property-car", "부동산·자동차: 계약과 보유 비용", (
        ("commission-calculation-method", "매매·전세·월세 복비 계산"),
        ("real-estate-commission", "12억 아파트 복비 청구서 예시"),
        ("property-tax-guide", "주택 재산세 납부와 계산"),
        ("vehicle-tax-sale-refund", "차를 판 뒤 자동차세 환급"),
    )),
    ("business", "사업자: 고지서·신고·보험료", (
        ("november-income-tax-interim-payment", "11월 종합소득세 중간예납"),
        ("november-health-insurance-after-closure", "폐업 후 11월 지역건보료"),
        ("vat-refund-output-input-tax", "매입세액과 부가세 환급"),
    )),
)


def add_related_posts(html: str, slug: str) -> str:
    """Refresh the generated footer; leave hand-authored related sections intact."""
    html = GENERATED_RELATED.sub("", html)
    if re.search(r'<h2\b[^>]*>\s*함께 읽으면 좋은 글\s*</h2>', html):
        return html
    related = json.loads(RELATED_POSTS_PATH.read_text(encoding="utf-8"))
    meta = next((post for post in POSTS if post["slug"] == slug), {})
    cards = meta.get("generatedCards", [])
    targets = [Path(href).stem for href, _ in cards] if cards else related["links"].get(slug, [])
    if not targets:
        return html
    if not 1 <= len(targets) <= 3 or len(set(targets)) != len(targets):
        raise ValueError(f"관련 글 개수 또는 중복 오류: {slug}")
    entries = []
    for target in targets:
        if target == slug or not re.fullmatch(r'[a-z0-9-]+', target):
            raise ValueError(f"관련 글 경로 오류: {slug} -> {target}")
        if not (OUT_DIR / f"{target}.html").is_file():
            raise ValueError(f"관련 글 HTML 누락: {target}")
        if cards:
            href, reason = cards[len(entries)]
            alt = meta.get("relatedImageAlt", {}).get(href, "")
            entries.append("      " + render_related_link(href, reason, alt))
            continue
        label, reason = related["posts"][target]
        entries.append(
            f'      <a href="/blog/{target}.html">{html_escape(label)}</a>\n'
            f'      <p>{html_escape(reason)}</p>'
        )
    section = ('    <div class="related-articles related-posts">\n'
               '      <h2>함께 읽으면 좋은 글</h2>\n'
               + "\n".join(entries) + '\n    </div>\n')
    if html.count('</article>') != 1:
        raise ValueError(f"본문 종료 위치가 모호합니다: {slug}")
    return html.replace('  </article>', section + '  </article>', 1)


def canonical_calculator_links(text):
    # Legacy links in old drafts continue to point to usable, indexable pages.
    return re.sub(r'(https://taxcalc\.co\.kr/|/)?#([a-z-]+/[a-z-]+)(?=["\)\s<]|$)',
                  lambda m: (m[1] or '/') + m[2] + '.html', text)

# ---------------------------------------------------------------------------
# 글 매핑 — 새 .md 추가 시 여기에만 항목 추가하면 됨
# ---------------------------------------------------------------------------

POSTS = [
    # (file_stem, slug, category_id, category_label, date, read_min, cta_href, cta_label, related[], customHtml)
    {
        "file": "퇴직금_계산기_블로그_포스팅",
        "slug": "severance-pay-guide",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-05-05",
        "readMin": 5,
        "customHtml": True,
    },
    {
        "file": "이자_배당소득세_절세팁",
        "slug": "dividend-tax-saving",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-05-05",
        "readMin": 5,
        "customHtml": True,
    },
    {
        "file": "오피스텔_취득세_블로그_포스팅",
        "slug": "officetel-acquisition",
        "category": "real-estate",
        "categoryLabel": "부동산 세금",
        "date": "2026-05-05",
        "readMin": 4,
        "customHtml": True,
    },
    # --- 사용자 직접 작성 글 (HTML 수기 작성 → customHtml=True, 인덱스에만 등록) ---
    {
        "file": "상속_증여세_비교_블로그_포스팅",
        "slug": "gift-vs-inheritance-tax",
        "category": "inherit",
        "categoryLabel": "상속·증여",
        "date": "2026-05-20",
        "readMin": 5,
        "customHtml": True,
    },
    {
        "file": "상속세_계산_절세팁_블로그_포스팅",
        "slug": "inheritance-tax-guide",
        "category": "inherit",
        "categoryLabel": "상속·증여",
        "date": "2026-05-20",
        "readMin": 5,
        "customHtml": True,
    },
    {
        "file": "상속세_과세대상_범위",
        "slug": "inheritance-taxable-scope",
        "category": "inherit",
        "categoryLabel": "상속·증여",
        "date": "2026-06-16",
        "readMin": 5,
        "ctaHref": "/inherit/inheritance.html",
        "ctaLabel": "상속세 계산기",
        "related": [
            ("/inherit/inheritance.html", "상속세 계산기"),
            ("/inherit/gift.html", "증여세 계산기"),
            ("/real-estate/acquisition.html", "취득세 계산기"),
            ("/real-estate/capital-gains.html", "양도소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "4대보험_알아보기_블로그_포스팅",
        "slug": "four-major-insurance-guide",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-05-22",
        "readMin": 5,
        "customHtml": True,
    },
    {
        "file": "사회초년생_월세_세액공제_블로그_포스팅",
        "slug": "monthly-rent-tax-credit",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-05-28",
        "readMin": 4,
        "customHtml": True,
    },
    {
        "file": "사회초년생_연금저축_IRP_블로그_포스팅",
        "slug": "pension-saving-irp-credit",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-05-22",
        "modified": "2026-12-31",
        "readMin": 5,
        "showThumbnail": True,
        "ctaHref": "https://taxcalc.co.kr/#income/pension-saving",
        "ctaLabel": "연금저축·IRP 공제 계산기 열기",
        "ctaHeading": "300만 원을 어느 계좌에 넣을지 비교해 보세요",
        "ctaDescription": "2026년을 선택하고 총급여와 연금저축·IRP 납입액을 각각 입력하세요. 계산 결과는 예상 세액공제액이며 실제 환급액은 별도로 확인해야 합니다.",
        "related": [
            [
                "/blog/pension-loss-tax-credit.html",
                "연금계좌에서 손실이 났다면 납입액과 평가잔액 중 어떤 금액으로 세액공제를 계산하는지 확인해 보세요."
            ],
            [
                "/blog/isa-maturity-pension-extra-limit-2026.html",
                "ISA 만기금을 연금계좌로 옮겼다면 전환금액에 따라 공제 한도가 얼마나 늘어나는지 계산해 보세요."
            ]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "relatedImageAlt": {
            "/blog/pension-loss-tax-credit.html": "연금저축·IRP 손실 시 세액공제 계산, 납입액과 평가잔액 기준",
            "/blog/isa-maturity-pension-extra-limit-2026.html": "남색 바탕에 ISA 통장에서 돼지저금통으로 금화가 옮겨가고 ‘ISA 전환 한도 +200만 원’이라고 적힌 그림"
        },
        "customHtml": False,
    },
    {
        "file": "사회초년생_IRP_이유_블로그_포스팅",
        "slug": "irp-why-start-young",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-06-09",
        "readMin": 4,
        "customHtml": True,
    },
    {
        "file": "부동산_복비_블로그_포스팅",
        "slug": "real-estate-commission",
        "modified": "2026-11-10",
        "category": "real-estate",
        "categoryLabel": "부동산 세금",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/real-estate/commission.html",
        "ctaLabel": "부동산 중개수수료 계산기",
        "related": [
            ("/real-estate/commission.html", "부동산 중개수수료 계산기"),
            ("/real-estate/acquisition.html", "취득세 계산기"),
            ("/real-estate/total-cost.html", "부동산 매매 총비용 계산기"),
            ("/real-estate/stamp.html", "인지세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "부동산_복비_계산방법",
        "slug": "commission-calculation-method",
        "modified": "2026-11-10",
        "category": "real-estate",
        "categoryLabel": "부동산 세금",
        "date": "2026-06-16",
        "readMin": 5,
        "ctaHref": "/real-estate/commission.html",
        "ctaLabel": "부동산 중개수수료 계산기",
        "related": [
            ("/real-estate/commission.html", "부동산 중개수수료 계산기"),
            ("/real-estate/total-cost.html", "부동산 매매 총비용 계산기"),
            ("/real-estate/acquisition.html", "취득세 계산기"),
            ("/real-estate/officetel-acquisition.html", "오피스텔 취득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "연봉_5천_실수령액",
        "slug": "salary-50m-take-home",
        "modified": "2026-10-06",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-06-24",
        "readMin": 5,
        "ctaHref": "/income/salary.html",
        "ctaLabel": "연봉 실수령액 계산기",
        "related": [
            ("/income/salary.html", "연봉 실수령액 계산기"),
            ("/income/insurance.html", "4대보험 계산기"),
            ("/income/pension-saving.html", "연금저축 세액공제 계산기"),
            ("/income/rent-credit.html", "월세 세액공제 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "연봉_실수령액",
        "slug": "salary-take-home",
        "modified": "2026-10-06",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-06-23",
        "readMin": 5,
        "ctaHref": "/income/salary.html",
        "ctaLabel": "연봉 실수령액 계산기",
        "related": [
            ("/income/salary.html", "연봉 실수령액 계산기"),
            ("/income/insurance.html", "4대보험 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
            ("/income/severance.html", "퇴직금 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "자동차세_미납",
        "slug": "vehicle-tax-overdue",
        "modified": "2026-10-06",
        "category": "vehicle",
        "categoryLabel": "자동차",
        "date": "2026-06-22",
        "readMin": 5,
        "ctaHref": "/vehicle/overdue.html",
        "ctaLabel": "자동차세 체납 가산금 계산기",
        "related": [
            ("/vehicle/overdue.html", "자동차세 체납 가산금 계산기"),
            ("/vehicle/vehicle-tax.html", "자동차세 계산기"),
            ("/vehicle/acquisition.html", "자동차 취득세 계산기"),
            ("/fines/traffic.html", "교통 과태료 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "속도위반_과태료_블로그_포스팅",
        "slug": "speeding-fine-guide",
        "category": "fines",
        "categoryLabel": "과태료",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/fines/traffic.html",
        "ctaLabel": "교통 과태료 계산기",
        "related": [
            ("/fines/traffic.html", "교통 과태료 계산기"),
            ("/fines/parking.html", "주정차 위반 과태료 계산기"),
            ("/fines/living.html", "생활 과태료 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "자동차_취득세_블로그_포스팅",
        "slug": "vehicle-acquisition-tax-guide",
        "category": "vehicle",
        "categoryLabel": "자동차",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/vehicle/acquisition.html",
        "ctaLabel": "자동차 취득세 계산기",
        "related": [
            ("/vehicle/acquisition.html", "자동차 취득세 계산기"),
            ("/vehicle/buying.html", "자동차 구매 총비용 계산기"),
            ("/vehicle/vehicle-tax.html", "자동차세 계산기"),
            ("/vehicle/excise.html", "개별소비세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "자동차_할부금_계산방법",
        "slug": "vehicle-installment-calculation",
        "category": "loan",
        "categoryLabel": "대출",
        "date": "2026-06-21",
        "readMin": 5,
        "ctaHref": "/vehicle/installment.html",
        "ctaLabel": "자동차 할부금 계산기",
        "related": [
            ("/vehicle/installment.html", "자동차 할부금 계산기"),
            ("/vehicle/buying.html", "자동차 구매 총비용 계산기"),
            ("/vehicle/acquisition.html", "자동차 취득세 계산기"),
            ("/loan/calculator.html", "대출금 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "자동차_할부금_블로그_포스팅",
        "slug": "vehicle-installment-guide",
        "category": "loan",
        "categoryLabel": "대출",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/vehicle/installment.html",
        "ctaLabel": "자동차 할부금 계산기",
        "related": [
            ("/vehicle/installment.html", "자동차 할부금 계산기"),
            ("/vehicle/buying.html", "자동차 구매 총비용 계산기"),
            ("/loan/calculator.html", "대출금 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "DSR_계산",
        "slug": "dsr-calculation-guide",
        "modified": "2026-10-06",
        "category": "loan",
        "categoryLabel": "대출",
        "date": "2026-07-03",
        "readMin": 5,
        "ctaHref": "/loan/dsr.html",
        "ctaLabel": "DSR 계산기",
        "related": [
            ("/loan/dsr.html", "DSR 계산기"),
            ("/loan/calculator.html", "대출금 계산기"),
            ("/loan/ltv.html", "LTV 계산기"),
            ("/vehicle/installment.html", "자동차 할부금 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "재산세_계산_블로그_포스팅",
        "slug": "property-tax-guide",
        "category": "real-estate",
        "categoryLabel": "부동산 세금",
        "date": "2026-07-23",
        "readMin": 7,
        "ctaHref": "/real-estate/property-tax.html",
        "ctaLabel": "재산세 계산기",
        "related": [
            ("/real-estate/property-tax.html", "재산세 계산기"),
            ("/real-estate/comprehensive.html", "종합부동산세 계산기"),
            ("/real-estate/acquisition.html", "취득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "주식_배당소득세_블로그_포스팅",
        "slug": "stock-dividend-tax-guide",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/stocks/dividend.html",
        "ctaLabel": "배당소득세 계산기",
        "related": [
            ("/stocks/dividend.html", "배당소득세 계산기"),
            ("/income/interest-dividend.html", "이자·배당소득세 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
            ("/stocks/foreign.html", "해외주식 양도소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "해외주식_양도소득세_250만원_공제",
        "slug": "foreign-stock-capital-gains-deduction",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-07-03",
        "readMin": 5,
        "ctaHref": "/stocks/foreign.html",
        "ctaLabel": "해외주식 양도소득세 계산기",
        "related": [
            ("/stocks/foreign.html", "해외주식 양도소득세 계산기"),
            ("/stocks/domestic.html", "국내주식 양도소득세 계산기"),
            ("/stocks/dividend.html", "배당소득세 계산기"),
            ("/income/interest-dividend.html", "이자·배당소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "국내주식_양도소득세_대주주_기준",
        "slug": "domestic-stock-capital-gains-major-shareholder",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-07-06",
        "readMin": 6,
        "ctaHref": "/stocks/domestic.html",
        "ctaLabel": "국내주식 양도소득세 계산기",
        "related": [
            ("/stocks/domestic.html", "국내주식 양도소득세 계산기"),
            ("/stocks/foreign.html", "해외주식 양도소득세 계산기"),
            ("/stocks/transaction.html", "증권거래세 계산기"),
            ("/stocks/dividend.html", "배당소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "금융소득_종합과세_2천만원_초과_계산",
        "slug": "financial-income-comprehensive-tax-20m",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-07-14",
        "readMin": 5,
        "ctaHref": "/income/interest-dividend.html",
        "ctaLabel": "이자·배당소득세 계산기",
        "related": [
            ("/income/interest-dividend.html", "이자·배당소득세 계산기"),
            ("/stocks/dividend.html", "배당소득세 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
            ("/stocks/foreign.html", "해외주식 양도소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "월세_세액공제_총급여_8천만원_환급액",
        "slug": "monthly-rent-tax-credit-8m-refund",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-07-16",
        "readMin": 5,
        "ctaHref": "/income/rent-credit.html",
        "ctaLabel": "월세 세액공제 계산기",
        "related": [
            ("/income/rent-credit.html", "월세 세액공제 계산기"),
            ("/income/salary.html", "연봉 실수령액 계산기"),
            ("/income/pension-saving.html", "연금저축 세액공제 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "결혼세액공제_혼인신고_100만원_계산",
        "slug": "marriage-tax-credit-100m-guide",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-07-17",
        "readMin": 5,
        "ctaHref": "/income/comprehensive.html",
        "ctaLabel": "종합소득세 계산기",
        "related": [
            ("/income/comprehensive.html", "종합소득세 계산기"),
            ("/income/salary.html", "연봉 실수령액 계산기"),
            ("/income/rent-credit.html", "월세 세액공제 계산기"),
            ("/income/pension-saving.html", "연금저축 세액공제 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "신용카드_소득공제_총급여_25퍼센트_계산",
        "slug": "credit-card-deduction-25-percent",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-07-19",
        "modified": "2026-12-31",
        "readMin": 5,
        "showThumbnail": True,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 연말정산 계산기 열기",
        "ctaHeading": "총급여 4,800만 원을 넣어 연말정산 결과를 가늠해 보세요",
        "ctaDescription": "총급여와 이미 낸 세금을 본인 자료에 맞춰 입력해 보세요. 계산기는 카드별 사용액을 나눠 공제액을 자동 계산하지 않으므로 카드 공제액은 위 표와 회사 정산 자료에서 따로 확인하세요.",
        "related": [
            ("/income/salary.html", "연봉 실수령액 계산기"),
            ("/income/rent-credit.html", "월세 세액공제 계산기"),
        ],
        "generatedCards": [
            [
                "/blog/card-deduction-sibling-basic-dependent-2026.html",
                "기본공제를 받는 동생의 카드값까지 더했다면 가족 중 누구의 지출을 합산할 수 있는지 확인해 보세요."
            ],
            [
                "/blog/monthly-rent-cash-receipt-deduction-2026.html",
                "월세 현금영수증을 받았다면 카드 사용액과 월세 세액공제 여부에 따라 공제 효과가 어떻게 달라지는지 계산해 보세요."
            ],
            ["/blog/gym-pt-culture-tax-deduction.html", "시설 이용권과 PT를 함께 결제했을 때 인정되는 금액을 비교합니다."],
        ],
        "relatedImageAlt": {
            "/blog/gym-pt-culture-tax-deduction.html": "헬스장 공제 문구와 케틀벨, 영수증이 놓인 그림",
            "/blog/card-deduction-sibling-basic-dependent-2026.html": "‘동생 카드도 공제?’ 문구와 신용카드 두 장을 담은 그림",
            "/blog/monthly-rent-cash-receipt-deduction-2026.html": "월세 현금영수증 공제액 계산 문구와 아파트, 영수증, 계산기"
        },
        "customHtml": False,
    },
    {
        "file": "부가가치세_환급_매출세액_매입세액_계산",
        "slug": "vat-refund-output-input-tax",
        "category": "business",
        "categoryLabel": "사업 세금",
        "date": "2026-07-22",
        "readMin": 6,
        "ctaHref": "/income/vat.html",
        "ctaLabel": "부가가치세 계산기",
        "related": [
            ("/income/vat.html", "부가가치세 계산기"),
            ("/income/business.html", "사업소득세 계산기"),
            ("/income/penalty.html", "종합소득세 가산세 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "기타소득세_8.8_강연료_원고료_상금",
        "slug": "other-income-tax-8-8-guide",
        "category": "business",
        "categoryLabel": "사업 세금",
        "date": "2026-07-10",
        "readMin": 5,
        "ctaHref": "/income/other-income.html",
        "ctaLabel": "기타소득세 계산기",
        "related": [
            ("/income/other-income.html", "기타소득세 계산기"),
            ("/income/freelancer.html", "프리랜서 3.3% 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
            ("/income/business.html", "사업소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "종합소득세_가산세_신고_늦으면_얼마",
        "slug": "income-tax-penalty-late-filing",
        "category": "business",
        "categoryLabel": "사업 세금",
        "date": "2026-07-12",
        "readMin": 5,
        "ctaHref": "/income/penalty.html",
        "ctaLabel": "종합소득세 가산세 계산기",
        "related": [
            ("/income/penalty.html", "종합소득세 가산세 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
            ("/income/freelancer.html", "프리랜서 3.3% 계산기"),
            ("/income/business.html", "사업소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "주정차_위반_과태료_블로그_포스팅",
        "slug": "parking-violation-fine",
        "category": "fines",
        "categoryLabel": "과태료",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/fines/parking.html",
        "ctaLabel": "주정차 위반 과태료 계산기",
        "related": [
            ("/fines/parking.html", "주정차 위반 과태료 계산기"),
            ("/fines/traffic.html", "교통 과태료 계산기"),
            ("/fines/living.html", "생활 과태료 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "투기과열지구_대출계산_블로그_포스팅",
        "slug": "speculative-zone-ltv",
        "modified": "2026-10-06",
        "category": "loan",
        "categoryLabel": "대출",
        "date": "2026-05-12",
        "readMin": 4,
        "ctaHref": "/loan/ltv.html",
        "ctaLabel": "LTV 계산기",
        "related": [
            ("/loan/ltv.html", "LTV 계산기"),
            ("/loan/dsr.html", "DSR 계산기"),
            ("/loan/calculator.html", "대출금 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "주민세_8월_납부대상_금액_계산",
        "slug": "resident-tax-august-guide",
        "category": "other",
        "categoryLabel": "생활 세금",
        "date": "2026-07-24",
        "readMin": 7,
        "ctaHref": "/other/resident.html",
        "ctaLabel": "주민세 계산기",
        "related": [
            ("/other/resident.html", "주민세 계산기"),
            ("/income/business.html", "사업소득세 계산기"),
            ("/income/corporate.html", "법인세 계산기"),
            ("/real-estate/property-tax.html", "재산세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "혼인_출산_증여세_공제_1억5천만원_계산",
        "slug": "marriage-birth-gift-tax-deduction",
        "category": "inherit",
        "categoryLabel": "상속·증여",
        "date": "2026-07-28",
        "readMin": 8,
        "ctaHref": "/inherit/gift.html",
        "ctaLabel": "증여세 계산기",
        "related": [
            ("/inherit/gift.html", "증여세 계산기"),
            ("/blog/gift-vs-inheritance-tax.html", "증여와 상속 세금 비교"),
            ("/blog/marriage-tax-credit-100m-guide.html", "결혼세액공제 계산"),
            ("/inherit/inheritance.html", "상속세 계산기"),
        ],
        "customHtml": False,
    },
    {'file': '근로장려금_2026_지급일_지급액_계산', 'slug': 'earned-income-tax-credit-2026-payment', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-08-11', 'readMin': 5, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 연말정산 계산기 열기', 'related': [['/blog/eitc-half-year-december-payment-2026.html', '반기 신청으로 먼저 받는 금액과 정산 시점을 정기분 지급 내역과 구분해 보세요.'], ['/blog/salary-take-home.html', '급여명세서에서 원천징수한 소득세와 보험료를 나눠 보고 월급 실수령액을 확인하세요.']], 'customHtml': False, 'showThumbnail': True, 'relatedHeading': '함께 읽으면 좋은 글', 'modified': '2027-01-02', 'ctaHeading': '월급에서 미리 낸 소득세와 연말정산 결과를 비교해 보세요', 'ctaDescription': '매달 원천징수한 소득세와 연간 세액의 차이로 환급액이나 추가 납부액을 추정합니다. 2025년 귀속 급여와 근로장려금은 계산할 수 없습니다.', 'relatedImageAlt': {'/blog/eitc-half-year-december-payment-2026.html': '달력과 동전, 봉투 옆에 근로장려금 12월 17일 예정이라고 적은 이미지', '/blog/salary-take-home.html': '연봉 실수령액 계산 방법: 보험료와 소득세를 나눠 확인하는 순서 | 세금계산기 블로그'}},
    {
        "file": "10월_부가가치세_예정고지_계산",
        "slug": "october-vat-preliminary-notice",
        "category": "income",
        "categoryLabel": "소득 세금",
        "date": "2026-10-01",
        "readMin": 7,
        "ctaHref": "https://taxcalc.co.kr/#income/vat",
        "ctaLabel": "부가가치세 계산기",
        "related": [
            ("/blog/vat-refund-output-input-tax.html", "부가세 환급 계산"),
            ("/income/vat.html", "부가가치세 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "중도퇴사자_연말정산_재취업_환급",
        "slug": "mid-year-resignation-tax-settlement",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-05",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 계산기",
        "related": [
            ("/blog/credit-card-deduction-25-percent.html", "신용카드 소득공제 계산"),
            ("/income/employment.html", "근로소득세 계산기"),
            ("/income/comprehensive.html", "종합소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "의료비_세액공제_3퍼센트_실손보험금",
        "slug": "medical-expense-tax-credit-3-percent",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-07",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 간이 계산기",
        "related": [
            ("/blog/mid-year-resignation-tax-settlement.html", "중도퇴사자 연말정산 환급"),
            ("/blog/credit-card-deduction-25-percent.html", "신용카드 소득공제 계산"),
            ("/income/employment.html", "근로소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "부모님_인적공제_국민연금_소득100만원_계산",
        "slug": "parent-dependent-deduction-pension",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-08",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 간이 계산기",
        "related": [
            ("/blog/medical-expense-tax-credit-3-percent.html", "부모님 의료비 세액공제 기준"),
            ("/blog/mid-year-resignation-tax-settlement.html", "중도퇴사자 연말정산 환급"),
            ("/income/employment.html", "근로소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "교육비_세액공제_대학생_900만원_장학금_계산",
        "slug": "education-tax-credit-university-900",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-08",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "교육비 공제 영향 간이 비교",
        "related": [
            ("/blog/parent-dependent-deduction-pension.html", "부양가족 기본공제와 소득 기준"),
            ("/blog/medical-expense-tax-credit-3-percent.html", "의료비 세액공제 계산"),
            ("/income/employment.html", "근로소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "주택담보대출_이자_소득공제_한도_계산",
        "slug": "mortgage-interest-income-deduction",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-11",
        "readMin": 10,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "주담대 이자 공제 영향 간이 비교",
        "related": [
            ("/blog/housing-subscription-income-deduction.html", "청약 소득공제의 요건과 계산"),
            ("/blog/monthly-rent-tax-credit-8m-refund.html", "월세 세액공제와의 차이"),
            ("/income/employment.html", "근로소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "일용직_소득세_15만원_20만원_계산",
        "slug": "daily-worker-tax-15m-20m",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-14",
        "modified": "2026-12-30",
        "readMin": 5,
        "showThumbnail": True,
        "ctaHref": "https://taxcalc.co.kr/#income/daily-worker",
        "ctaLabel": "일용직 소득세 계산기 열기",
        "ctaHeading": "같은 일당으로 매일 지급과 일괄 지급을 비교해 보세요",
        "ctaDescription": "비과세 급여를 뺀 일당과 근무일수를 입력한 뒤 지급 방식을 선택해 예상 소득세와 지방소득세를 확인하세요.",
        "related": [
            [
                "/blog/variable-pay-wage-statement-calculation-2026.html",
                "일당에서 빠진 돈이 세금인지 보험료인지 구분하려면 임금명세서에서 공제 항목과 금액을 찾는 법을 살펴보세요."
            ],
            [
                "/blog/employment-insurance-history-vs-daily-record-2026.html",
                "일한 날짜를 대조할 때 고용보험 자격이력에 일용직 기록이 보이지 않으면 일용근로내역서 확인 방법을 알아보세요."
            ]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "relatedImageAlt": {
            "/blog/variable-pay-wage-statement-calculation-2026.html": "왼쪽에 ‘임금명세서’와 ‘입금액만?’이 두 줄로 적혀 있고 오른쪽에 급여 내역이 적힌 종이와 돋보기, 작은 시계가 있는 입체 그림",
            "/blog/employment-insurance-history-vs-daily-record-2026.html": "왼쪽에 ‘일용직 기록’과 ‘왜 없지?’가 두 줄로 적혀 있고 오른쪽에 노란 안전모와 흰 서류, 돋보기가 놓인 그림"
        },
        "customHtml": False,
    },
    {
        "file": "보험료_세액공제_100만원_맞벌이_계산",
        "slug": "insurance-premium-tax-credit-100m",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-14",
        "readMin": 9,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "급여와 기납부세액 구조 참고",
        "ctaHeading": "급여와 기납부세액의 관계 참고",
        "ctaDescription": "이 간이 계산기는 보장성보험료 12%·15% 세액공제를 지원하지 않습니다. 이번 보험료 납입액이나 공제액을 보험료 칸에 입력하지 말고, 확정 연말정산은 회사·홈택스에서 확인하세요.",
        "related": [
            ("/blog/medical-expense-tax-credit-3-percent.html", "보험료와 실손보험금의 차이"),
            ("/blog/parent-dependent-deduction-pension.html", "부모님 기본공제의 소득 기준"),
            ("/blog/mid-year-resignation-tax-settlement.html", "중도퇴사 연말정산과 결정세액"),
            ("/income/employment.html", "근로소득세 간이 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "전세대출_소득공제_원리금40_청약합산400_계산",
        "slug": "jeonse-loan-principal-interest-deduction",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-13",
        "modified": "2026-12-31",
        "readMin": 5,
        "showThumbnail": True,
        "normalizeRelatedAmounts": True,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 연말정산 계산기 열기",
        "ctaHeading": "전세대출과 청약 공제액을 넣어 예상 세금을 비교해 보세요",
        "ctaDescription": "총급여와 이미 낸 세금을 같게 두고 주택자금 소득공제액을 3,600,000원에서 4,000,000원으로 바꿔 보세요. 두 결과의 차이가 이번 예시에서 100만 원을 더 갚았을 때의 예상 세금 차이입니다.",
        "related": [
            [
                "/blog/housing-subscription-income-deduction.html",
                "본인과 배우자가 각각 청약통장에 납입했다면 누가 공제를 받을 수 있는지 확인해 보세요."
            ],
            [
                "/blog/mortgage-interest-income-deduction.html",
                "전셋집을 나와 집을 샀다면 주택담보대출 이자에 적용되는 요건과 한도를 살펴보세요."
            ],
            [
                "/blog/monthly-rent-tax-credit-8m-refund.html",
                "보증금 외에 월세도 낸다면 월세 세액공제액과 실제 환급액이 어떻게 다른지 비교해 보세요."
            ]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "relatedImageAlt": {
            "/blog/housing-subscription-income-deduction.html": "주택청약 소득공제 문구 옆에 주택 모형과 40%를 표시한 그림",
            "/blog/mortgage-interest-income-deduction.html": "주택담보대출 이자 소득공제 문구와 원금 및 이자를 구분한 상환 서류",
            "/blog/monthly-rent-tax-credit-8m-refund.html": "월세 세액공제 계산 문구와 임대차계약서, 계산기 그림"
        },
        "customHtml": False,
    },
    {
        "file": "중소기업_취업자_소득세_감면_90_계산",
        "slug": "sme-employee-income-tax-reduction",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-10",
        "readMin": 9,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "감면 전 근로소득세 구조 참고",
        "related": [
            ("/blog/mid-year-resignation-tax-settlement.html", "중도퇴사자의 연말정산"),
            ("/blog/credit-card-deduction-25-percent.html", "신용카드 소득공제 기준"),
            ("/income/employment.html", "근로소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "주택청약_소득공제_300만원_무주택_계산",
        "slug": "housing-subscription-income-deduction",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-10",
        "readMin": 9,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "청약 소득공제 영향 간이 비교",
        "related": [
            ("/blog/monthly-rent-tax-credit-8m-refund.html", "월세 세액공제의 조건과 계산"),
            ("/blog/credit-card-deduction-25-percent.html", "신용카드 소득공제 기준"),
            ("/income/employment.html", "근로소득세 계산기"),
        ],
        "customHtml": False,
    },
    {
        "file": "11월_종합소득세_중간예납_고지서_계산",
        "slug": "november-income-tax-interim-payment",
        "category": "business",
        "categoryLabel": "사업 세금",
        "date": "2026-10-16",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/comprehensive",
        "ctaLabel": "연간 종합소득세 기본 구조 참고",
        "ctaHeading": "연간 소득세 계산 구조를 함께 살펴보세요",
        "ctaDescription": "이 간이 계산기는 연간 산출세액의 기본 구조를 보여줍니다. 중간예납기준액·상반기 추계액·30% 요건·기납부세액은 자동 계산하지 않으며, 지방소득세 표시와 본문의 국세 사례를 구분해 보세요.",
        "related": [
            [
                "/income/comprehensive.html",
                "종합소득세 계산기"
            ],
            [
                "/blog/october-vat-preliminary-notice.html",
                "부가세 예정고지와 신고 전환"
            ],
            [
                "/income/freelancer.html",
                "프리랜서 원천징수 계산기"
            ]
        ],
        "customHtml": False
    },
    {'file': '노란우산_소득공제_600만원_절세효과_계산',
     'slug': 'yellow-umbrella-income-deduction',
     'category': 'business',
     'categoryLabel': '사업 세금',
     'date': '2026-10-17',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#income/comprehensive',
     'ctaLabel': '연간 종합소득세 기본 구조 참고',
     'ctaHeading': '소득세의 누진세율 구조를 함께 확인하세요',
     'ctaDescription': '이 간이 계산기는 연간 소득세의 기본 구조를 보여줍니다. 노란우산 가입 자격·소득별 공제한도·임대업 안분·해약 세금·최종 환급액은 자동 계산하지 '
                       '않으므로 실제 공제는 납부내역과 신고 자료로 확인하세요.',
     'related': [('/income/comprehensive.html', '종합소득세 계산기'),
                 ('/blog/november-income-tax-interim-payment.html', '11월 종합소득세 중간예납 확인법')],
     'customHtml': False},
    {
        "file": "자동차세_매도_연납환급_이전등록일_일할계산",
        "slug": "vehicle-tax-sale-refund",
        "category": "vehicle",
        "categoryLabel": "자동차 세금",
        "date": "2026-10-19",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#vehicle/vehicle-tax",
        "ctaLabel": "연간 자동차세 규모 참고",
        "ctaHeading": "연간 세액과 매도 정산액을 구분해 보세요",
        "ctaDescription": "이 도구는 연간 자동차세 규모를 참고하는 간이 계산기입니다. 이전등록일별 일할정산·실제 기납부액·납부승계·지자체 환급결정액은 자동 계산하지 않으므로 실제 고지서와 정산 자료를 함께 확인하세요.",
        "related": [
            ["/vehicle/vehicle-tax.html", "자동차세 계산기"],
            ["/blog/vehicle-tax-overdue.html", "자동차세 미납 확인"],
            ["/vehicle/acquisition.html", "자동차 취득세 계산기"]
        ],
        "customHtml": False
    },
    {
        "file": "해외주식_손익통산_평가손실_양도소득세_계산",
        "slug": "foreign-stock-loss-netting",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-10-21",
        "readMin": 9,
        "ctaHref": "https://taxcalc.co.kr/#stocks/foreign",
        "ctaLabel": "확정손익으로 해외주식 양도세 비교",
        "ctaHeading": "평가손익 대신 신고용 원화 금액을 넣어 보세요",
        "ctaDescription": "원화 매도·취득금액과 필요경비, 다른 과세대상 주식의 같은 해 손익을 입력하는 일반 세율 간이 계산기입니다. 증권사 자료·과거 결제일 환율·과세대상 판정·RIA 특례·신고를 자동 처리하지 않습니다.",
        "related": [
            ["/blog/foreign-stock-capital-gains-deduction.html", "해외주식 250만 원 기본공제: 매도대금과 양도차익의 차이"],
            ["/blog/domestic-stock-capital-gains-major-shareholder.html", "국내주식 양도소득세 과세대상: 통산 가능한 국내주식 구분"]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "S&P500_ETF_국내상장_미국상장_세금_비교",
        "slug": "sp500-etf-domestic-us-tax",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-10-22",
        "readMin": 9,
        "ctaHref": "https://taxcalc.co.kr/#stocks/foreign",
        "ctaLabel": "미국 상장 ETF 양도세 참고 계산",
        "ctaHeading": "상장 시장을 확인한 뒤 계산하세요",
        "ctaDescription": "미국 상장 ETF의 일반적인 장내 매도에 해당하는 원화 양도손익을 비교하는 도구입니다. 국내 상장 해외 ETF의 과표기준가격·보유기간 과세·분배금·종합과세는 계산하지 않습니다. 과거 환율·취득가액·외국납부세액과 별도 특례는 실제 자료로 확인하세요.",
        "related": [
            ["/blog/foreign-stock-loss-netting.html", "해외주식 손익통산: 평가손실과 실제 매도손실의 차이"],
            ["/blog/financial-income-comprehensive-tax-20m.html", "금융소득 종합과세: 이자·배당 합계 2천만 원 기준"]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "ISA_만기_해지_재가입_3년_세금_계산",
        "slug": "isa-maturity-renewal-rejoin",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-10-23",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/interest-dividend",
        "ctaLabel": "일반계좌 이자·배당세 참고 계산",
        "ctaHeading": "ISA와 비교할 일반계좌의 과세를 살펴보세요",
        "ctaDescription": "일반계좌 이자·배당소득세를 비교하는 간이 도구입니다. ISA의 상품별 손익통산·비과세 한도·해지 정산 세액·연장 및 재가입 자격은 계산하지 않습니다. ISA 예상세금은 금융회사 자료를 확인하세요.",
        "related": [
            ["/blog/sp500-etf-domestic-us-tax.html", "S&P500 ETF 세금 비교 — ISA와 비교할 일반계좌의 과세 구분"],
            ["/blog/financial-income-comprehensive-tax-20m.html", "금융소득 종합과세 — ISA 가입·연장 자격 확인에 필요한 기준"]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "고향사랑기부금_10만원_20만원_세액공제_계산",
        "slug": "gohyang-donation-tax-credit",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-23",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "급여와 기납부세액 구조 참고",
        "ctaHeading": "고향사랑기부금은 별도 정산 자료로 확인하세요",
        "ctaDescription": "이 간이 계산기의 일반 기부금 칸은 고향사랑기부금의 첫 10만 원 전액·다음 구간 44%를 지원하지 않습니다. 이번 기부금이나 공제액을 입력하지 말고, 실제 반영과 최종 환급액은 회사·홈택스에서 확인하세요.",
        "related": [
            ["/blog/sme-employee-income-tax-reduction.html", "중소기업 소득세 감면 — 올해 예상 세액을 확인할 때 함께 볼 조건"],
            ["/blog/mid-year-resignation-tax-settlement.html", "중도퇴사 연말정산 — 결정세액과 추가 환급의 차이"]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "연금저축_IRP_손실_세액공제_납입액_기준",
        "slug": "pension-loss-tax-credit",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-24",
        "modified": "2026-12-31",
        "readMin": 5,
        "showThumbnail": True,
        "normalizeRelatedAmounts": True,
        "ctaHref": "https://taxcalc.co.kr/#income/pension-saving",
        "ctaLabel": "연금저축·IRP 세액공제 계산하기",
        "ctaHeading": "100만 원을 더 넣으면 공제액이 얼마나 늘까요?",
        "ctaDescription": "총급여와 올해 본인 납입액을 입력하고 연금저축과 IRP에 각각 100만 원을 더 넣을 때의 예상액을 비교해 보세요. 지방소득세 포함 여부에 따라 본문의 국세 계산액과 차이가 납니다.",
        "related": [
            [
                "/blog/pension-saving-irp-credit.html",
                "연금저축과 IRP에 나누어 납입했다면 두 계좌의 공제 한도와 소득 구간별 예상액을 비교해 보세요."
            ],
            [
                "/blog/pension-savings-withdrawal-tax.html",
                "손실이 난 계좌를 해지할 계획이라면 공제받은 원금과 미공제 납입액에 따라 세금이 어떻게 달라지는지 확인하세요."
            ],
            [
                "/blog/isa-maturity-pension-extra-limit-2026.html",
                "ISA 만기금을 연금계좌로 옮겼다면 일반 납입 한도에 얼마가 추가되는지 계산해 보세요."
            ]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "relatedImageAlt": {
            "/blog/pension-saving-irp-credit.html": "‘연금저축 600만 원’과 ‘IRP 합산 900만 원’ 문구 옆에 연금저축과 IRP로 표시한 저금통 두 개와 금화가 놓인 입체 그림",
            "/blog/pension-savings-withdrawal-tax.html": "연금저축 해지 세금 계산: 공제받은 원금과 미공제 납입액의 차이",
            "/blog/isa-maturity-pension-extra-limit-2026.html": "남색 바탕에 ISA 통장에서 돼지저금통으로 금화가 옮겨가고 ‘ISA 전환 한도 +200만 원’이라고 적힌 그림"
        },
        "customHtml": False
    },
    {
        "file": "배당금_건강보험_피부양자_소득_재산_기준",
        "slug": "dividend-health-insurance-dependent",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-10-25",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/interest-dividend",
        "ctaLabel": "일반 이자·배당세 구조 참고",
        "ctaHeading": "건강보험 자격은 공단 반영 자료로 확인하세요",
        "ctaDescription": "일반 금융소득의 세금 구조를 살펴보는 간이 도구입니다. 피부양자 자격·재산요건·지역보험료를 판정하지 않으며, 배당 분리과세 특례 등 개별 제도를 모두 반영하지 않습니다.",
        "related": [
            ["/blog/financial-income-comprehensive-tax-20m.html", "금융소득 종합과세 — 건강보험과 구분할 세금 기준"],
            ["/blog/parent-dependent-deduction-pension.html", "부모님 인적공제 — 국민연금과 연말정산의 별도 기준"]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "맞벌이_부부_연말정산_공제_배분_기준",
        "slug": "dual-income-year-end-deductions",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-26",
        "readMin": 10,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "각자 급여의 세금 구조 참고",
        "ctaHeading": "부부의 최종 공제 배분은 정산 자료로 비교하세요",
        "ctaDescription": "각자의 근로소득세 계산 흐름을 살펴보는 간이 도구입니다. 부부 공제 배분 최적화·가족 자격·실제 부담자 판정과 귀속연도별 카드·자녀·한도·특례를 모두 처리하지 않으므로 확정 신고 계산과 구분하세요.",
        "related": [
            ["/blog/credit-card-deduction-25-percent.html", "신용카드 소득공제 — 25% 문턱 이후의 계산 순서"],
            ["/blog/medical-expense-tax-credit-3-percent.html", "의료비 세액공제 — 실손보험금 차감과 3% 기준"],
            ["/blog/parental-leave-spouse-deduction.html", "육아휴직 중이라면 배우자 기본공제에 어떤 소득을 포함하는지 확인하세요."]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "육아휴직_배우자_기본공제_연말정산_기준",
        "slug": "parental-leave-spouse-deduction",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-10-28",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 계산 흐름 살펴보기",
        "ctaHeading": "배우자 자격은 해당 연도의 실제 소득자료로 확인하세요",
        "ctaDescription": "간이 계산기는 급여의 세금 구조를 참고하는 도구이며 배우자 공제 자격과 육아휴직기간·카드 공제를 판정하지 않습니다.",
        "related": [
            ["/blog/dual-income-year-end-deductions.html", "맞벌이 부부 연말정산 — 자녀·카드·의료비 배분 기준"],
            ["/blog/medical-expense-tax-credit-3-percent.html", "의료비 세액공제 — 실제 부담자와 3% 기준"]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "부모님_생활비_용돈_증여세_적금_판단기준",
        "slug": "parent-support-living-expenses-gift-tax",
        "category": "inherit",
        "categoryLabel": "상속·증여",
        "date": "2026-10-31",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#inherit/gift",
        "ctaLabel": "일반 증여세 계산 흐름 살펴보기",
        "ctaHeading": "생활비 여부를 판단한 다음 세액을 계산하세요",
        "ctaDescription": "직계비속 → 직계존속 관계의 일반 증여세 참고 도구입니다. 생활비 비과세나 부양 필요성, 여러 직계비속의 공제 사용을 자동 판정하지 않습니다.",
        "related": [
            [
                "/blog/parent-dependent-deduction-pension.html",
                "부모님 인적공제 — 증여세와 구분할 연말정산 소득요건"
            ],
            [
                "/blog/dividend-health-insurance-dependent.html",
                "부모님 건강보험 피부양자 — 배당·연금·재산의 별도 기준"
            ]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "연금저축_해지_세금_공제받지않은_납입액_인출순서",
        "slug": "pension-savings-withdrawal-tax",
        "category": "finance",
        "categoryLabel": "금융 세금",
        "date": "2026-11-05",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/pension-saving",
        "ctaLabel": "납입 단계의 공제 구조 살펴보기",
        "ctaHeading": "해지 실수령액은 금융회사 지급내역으로 확인하세요",
        "ctaDescription": "총급여와 연간 납입액을 이용한 공제 가능액 참고 도구입니다. 실제 공제 이력·과세제외 잔액·해지 세금·최종 환급액을 확정하지 않습니다.",
        "related": [
            [
                "/blog/pension-loss-tax-credit.html",
                "연금계좌 손실 — 납입액과 평가잔액의 공제 기준"
            ],
            [
                "/blog/isa-maturity-renewal-rejoin.html",
                "ISA 만기 — 현금 수령과 연금계좌 전환의 차이"
            ]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "초등_저학년_예체능_학원비_교육비_세액공제",
        "slug": "elementary-arts-academy-tax-credit",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-11-05",
        "readMin": 7,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득세 계산기에 교육비 반영하기",
        "ctaHeading": "한도를 반영한 적격 교육비로 계산하세요",
        "ctaDescription": "교육비 항목은 입력액에 15%를 적용하는 참고 도구입니다. 자녀·기관·과정 요건과 자녀별 한도는 먼저 확인하세요.",
        "related": [
            [
                "/blog/education-tax-credit-university-900.html",
                "대학생 등록금 교육비 공제 — 별도 한도와 장학금"
            ],
            [
                "/blog/dual-income-year-end-deductions.html",
                "맞벌이 연말정산 — 자녀와 공제 항목 확인 순서"
            ],
            ["/blog/childcare-allowance-tax-exemption.html", "회사 보육수당과 직접 낸 교육비는 다릅니다. 급여에서 비과세되는 보육수당 기준을 확인하세요."]
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "보육수당_비과세_자녀별_월한도_급여명세서",
        "slug": "childcare-allowance-tax-exemption",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-11-06",
        "readMin": 6,
        "ctaHref": "https://taxcalc.co.kr/#income/salary",
        "ctaLabel": "연봉·월급 실수령액 계산하기",
        "ctaHeading": "비과세 수당을 반영해 월급을 비교하세요",
        "ctaDescription": "공제 전 지급액과 확인된 월 비과세액을 각각 입력하는 참고 계산기입니다.",
        "customHtml": False
    },
    {
        "file": "폐업_11월_지역건보료_소득조정_정산",
        "slug": "november-health-insurance-after-closure",
        "category": "business",
        "categoryLabel": "사업 세금",
        "date": "2026-11-08",
        "readMin": 6,
        "ctaHref": "https://taxcalc.co.kr/#income/comprehensive",
        "ctaLabel": "종합소득세 계산기 열기",
        "ctaHeading": "폐업 전후의 소득세도 확인하세요",
        "ctaDescription": "가게 소득과 재취업 소득에 대한 세금을 살펴보는 도구입니다. 지역가입자 보험료는 공단 고지서에서 확인하세요.",
        "customHtml": False
    },
    {
        "file": "주말부부_월세_세액공제_부부합산_계산",
        "slug": "weekend-couple-rent-tax-credit",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-11-08",
        "readMin": 5,
        "ctaHref": "https://taxcalc.co.kr/#income/rent-credit",
        "ctaLabel": "월세 세액공제 계산기 열기",
        "ctaHeading": "각자 인정되는 월세로 세액공제액을 비교하세요",
        "ctaDescription": "부부 합산 한도를 먼저 적용한 뒤 각자의 월세 세액공제를 가늠할 수 있습니다.",
        "customHtml": False
    },
    {
        "file": "헬스장_PT_문화비_소득공제_시설이용료_계산",
        "slug": "gym-pt-culture-tax-deduction",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-11-08",
        "readMin": 5,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "연말정산 계산기 열기",
        "ctaHeading": "총급여와 미리 낸 세금으로 정산 결과를 비교하세요",
        "ctaDescription": "헬스장 결제액의 시설 이용분은 영수증으로 구분하고, 계산기는 전체 연말정산 흐름을 확인하는 데 활용하세요.",
        "related": [("/income/salary.html", "총급여와 월급 실수령액 비교")],
        "customHtml": False
    },
    {
        "file": "종부세_분납_250만원_농특세_납부액_계산",
        "slug": "comprehensive-property-tax-installment",
        "category": "real-estate",
        "categoryLabel": "부동산 세금",
        "date": "2026-11-11",
        "readMin": 6,
        "ctaHref": "https://taxcalc.co.kr/#real-estate/comprehensive",
        "ctaLabel": "종합부동산세 예상 세액 살펴보기",
        "ctaHeading": "분납 전에는 종부세와 농특세를 구분하세요",
        "ctaDescription": "보유 조건에 따른 예상 세액을 보는 도구입니다. 실제 분납 금액과 신청·납부기한은 홈택스 고지 내역으로 확인하세요.",
        "customHtml": False
    },
    {
        "file": "현금영수증_휴대전화번호_등록_누락조회",
        "slug": "cash-receipt-phone-registration",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-11-12",
        "readMin": 7,
        "ctaHref": "https://taxcalc.co.kr/#income/employment",
        "ctaLabel": "근로소득 연말정산 예상 세금 계산하기",
        "ctaHeading": "누락 자료를 정리한 뒤 전체 정산 결과를 비교하세요",
        "ctaDescription": "현금영수증 등록과 조회는 홈택스·손택스에서 진행합니다. 계산기는 공제 자료와 기납부세액을 바탕으로 예상 정산 흐름을 살펴보는 참고 도구입니다.",
        "related": [
            ("/blog/credit-card-deduction-25-percent.html", "신용카드 소득공제 계산 — 등록 후 확인할 총급여 25% 기준과 결제수단별 공제율")
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "중고거래_당근_종합소득세_사업소득_기준",
        "slug": "secondhand-trade-income-tax",
        "category": "business",
        "categoryLabel": "사업 세금",
        "date": "2026-11-12",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/comprehensive",
        "ctaLabel": "종합소득세 예상 세금 비교하기",
        "ctaHeading": "사업소득으로 확인된 금액으로 계산하세요",
        "ctaDescription": "판매대금 전체가 아니라 인정되는 필요경비를 차감한 사업소득금액을 입력합니다. 계산기는 거래의 사업성 판정이나 실제 신고를 대신하지 않습니다.",
        "related": [
            ("/blog/income-tax-penalty-late-filing.html", "종합소득세 가산세 계산 — 신고 대상인데 기한을 놓친 경우의 확인사항")
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "부동산_배액배상_기타소득_원천징수_종합소득세",
        "slug": "real-estate-double-deposit-compensation-tax",
        "category": "real-estate",
        "categoryLabel": "부동산 세금",
        "date": "2026-11-12",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#income/comprehensive",
        "ctaLabel": "배상금을 합산한 종합소득세 예상액 비교하기",
        "ctaHeading": "반환 계약금을 제외한 기타소득금액으로 계산하세요",
        "ctaDescription": "과세 대상 추가 배상금에서 인정되는 필요경비를 차감한 금액을 입력합니다. 실제 신고에서는 원천징수세액 등을 별도로 확인해야 합니다.",
        "related": [
            ("/blog/other-income-tax-8-8-guide.html", "강연료·원고료의 기타소득 8.8% 계산 — 배상금과 다른 필요경비율 비교")
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "스톡옵션_RSU_RSA_주식성과급_세금_계산",
        "slug": "stock-option-rsu-share-compensation-tax",
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-11-12",
        "readMin": 9,
        "ctaHref": "https://taxcalc.co.kr/#income/comprehensive",
        "ctaLabel": "주식 보상 반영 전후 예상 세금 비교하기",
        "ctaHeading": "총급여와 근로소득금액을 구분해 입력하세요",
        "ctaDescription": "회사에서 확인한 주식 보상 소득을 급여와 합산하고 근로소득공제를 반영한 금액을 사용합니다. 계산기는 소득 귀속·주식 평가·벤처기업 특례를 자동 판단하지 않습니다.",
        "related": [
            ("/blog/mid-year-resignation-tax-settlement.html", "중도퇴사자 연말정산 — 행사 시점을 검토할 때 함께 볼 마지막 급여와 원천징수 내역")
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {
        "file": "부모님_전세금_차용증_무이자대출_증여세_계산",
        "slug": "family-loan-promissory-note-gift-tax",
        "category": "inherit",
        "categoryLabel": "상속·증여",
        "date": "2026-11-15",
        "readMin": 8,
        "ctaHref": "https://taxcalc.co.kr/#inherit/gift",
        "ctaLabel": "실제 증여액의 예상 증여세 계산하기",
        "ctaHeading": "대출과 증여를 구분한 뒤 계산하세요",
        "ctaDescription": "실제 증여하기로 정한 금액만 입력합니다. 계산기는 가족 간 차입 인정 여부나 무이자·저리 대출 이익을 자동 판단하지 않습니다.",
        "related": [
            ("/blog/parent-support-living-expenses-gift-tax.html", "부모님 생활비·용돈 증여세 — 대출과 별도로 실제 사용처가 중요한 이유"),
            ("/blog/marriage-birth-gift-tax-deduction.html", "혼인·출산 증여재산공제 — 전세금 일부를 증여하기로 했다면 확인할 공제")
        ],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False
    },
    {'file': '생애최초_취득세_감면누락_경정청구_환급',
     'slug': 'first-home-acquisition-tax-refund',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-11-15',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#real-estate/acquisition',
     'ctaLabel': '예상 취득세 비교하기',
     'ctaHeading': '예상 세액과 실제 환급 판단을 구분하세요',
     'ctaDescription': '일반 생애최초·인구감소지역 한도의 예상 계산입니다. 소형 비아파트 특례 전체, 과거 법령과 청구기한·추징 여부는 관할 지자체에 확인하세요.',
     'related': [('/blog/mortgage-interest-income-deduction.html', '주담대 이자 소득공제 — 주택 구입 뒤 연말정산에서 확인할 별도 공제'),
                 ('/blog/family-loan-promissory-note-gift-tax.html',
                  '부모님 자금 차용과 증여세 — 주택 자금 조달 때 감면과 별도로 확인할 세금')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '해외직구_반품_관세부가세_환급_신청',
     'slug': 'overseas-return-customs-vat-refund',
     'category': 'other',
     'categoryLabel': '기타 세금',
     'date': '2026-11-15',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#income/customs',
     'ctaLabel': '구매 전 예상 관부가세 비교하기',
     'ctaHeading': '반품 환급은 실제 납부 내역으로 확인하세요',
     'ctaDescription': '일반적인 구매 예상 세액을 비교하는 도구입니다. 반품 환급액·수출신고 필요 여부·기한·환급권 양도를 자동 판단하지 않습니다.',
     'related': [('/blog/secondhand-trade-income-tax.html',
                  '당근 중고거래와 종합소득세 — 해외 반품 대신 국내 판매를 선택할 때 구분할 세금')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '복지포인트_근로소득_과세_급여명세서_확인',
     'slug': 'welfare-points-income-tax',
     'category': 'income',
     'categoryLabel': '소득세',
     'date': '2026-11-15',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득세 계산 흐름 비교하기',
     'ctaHeading': '포인트가 반영된 연간 총급여를 확인하세요',
     'ctaDescription': '근로소득공제 전 총급여를 한 번만 입력하는 간이 비교 도구입니다. 개별 공제 전체·포인트 과세 시기·기금 판정·회사 원천징수 및 비현금 정산을 모두 '
                       '반영하지 않습니다.',
     'related': [('/blog/stock-option-rsu-share-compensation-tax.html',
                  '스톡옵션·RSU·RSA 세금 — 비현금 보상의 근로소득과 과세 시기 이해하기')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '이혼_재산분할_위자료_취득세_양도소득세',
     'slug': 'divorce-property-division-tax',
     'category': 'real-estate',
     'categoryLabel': '부동산 세금',
     'date': '2026-11-16',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#real-estate/acquisition',
     'ctaLabel': '일반 매매 취득세 비교하기',
     'ctaHeading': '재산분할과 일반 매매의 계산을 구분하세요',
     'ctaDescription': '이 계산기는 일반적인 매매 취득세 비교용입니다. 재산분할 특례·위자료 대물변제의 취득 유형과 세액을 계산하지 않으므로 해당 신고 세액으로 사용하지 '
                       '마세요.',
     'related': [('/blog/first-home-acquisition-tax-refund.html',
                  '생애최초 취득세 감면과 경정청구 — 일반 매수의 별도 요건을 비교하는 글이며 재산분할 적용 안내는 아닙니다')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '유튜브_소액수익_사업자등록_과세면세_신고기준',
     'slug': 'youtube-small-income-business-registration',
     'category': 'business',
     'categoryLabel': '사업 세금',
     'date': '2026-11-16',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#income/comprehensive',
     'ctaLabel': '종합소득세 기본 흐름 살펴보기',
     'ctaHeading': '매출 대신 소득금액을 넣어 비교하세요',
     'ctaDescription': '사업소득에는 필요경비 반영 후 금액을, 근로소득에는 근로소득공제 후 금액을 입력합니다. 실제 세액공제·기납부세액 등을 모두 반영하지 않아 최종 추가 '
                       '납부액이나 환급액을 확정하는 도구는 아닙니다.',
     'related': [('/blog/secondhand-trade-income-tax.html',
                  '당근 중고거래 종합소득세 기준 — 일상적 처분과 반복하는 사업, 수입과 소득금액의 차이를 비교하세요')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국민연금_추납_소득공제_납부연도_환급액',
     'slug': 'national-pension-catchup-tax-deduction',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-17',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#income/comprehensive',
     'ctaLabel': '소득공제 전후 기본 세율 비교',
     'ctaHeading': '확인한 공제액을 중복 없이 반영하세요',
     'ctaDescription': '근로소득금액·사업소득금액과 소득공제 합계로 기본 세율 흐름을 비교합니다. 추납 공제 자격·한도를 자동 판정하거나 실제 세액공제·기납부세액을 모두 '
                       '반영하지 않아 최종 환급액을 확정할 수 없습니다.',
     'related': [('/blog/pension-loss-tax-credit.html',
                  '연금저축·IRP 손실과 세액공제 — 국민연금 추납의 소득공제와 다른 계산 구조를 비교하세요')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '면세점_가방_입국관세_800달러_자진신고_계산',
     'slug': 'duty-free-bag-arrival-tax',
     'category': 'other',
     'categoryLabel': '기타 세금',
     'date': '2026-11-17',
     'readMin': 8,
     'ctaHref': 'https://www.customs.go.kr/kcs/ad/tax/ItemTaxCalculation.do',
     'ctaLabel': '여행자 휴대품 예상세액 조회',
     'ctaHeading': '휴대품은 여행자 기준으로 확인하세요',
     'ctaDescription': '관세청 계산기에서 반입 품목과 가격으로 예상 세액을 확인합니다. 실제 인정 가격·세관 환율·고급 가방 별도 과세·면세 범위 배분에 따라 최종 세액은 '
                       '달라집니다.',
     'related': [('/blog/overseas-return-customs-vat-refund.html',
                  '해외직구 반품 관세·부가세 환급 — 택배 직구 반품 때 챙길 증빙과 환급 절차를 비교하세요')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '로또_당첨금_가족증여_공동구매_증여세_계산',
     'slug': 'lottery-winnings-family-gift-tax',
     'category': 'inherit',
     'categoryLabel': '상속·증여',
     'date': '2026-11-17',
     'readMin': 9,
     'ctaHref': 'https://taxcalc.co.kr/#inherit/gift',
     'ctaLabel': '가족 관계별 증여세 예상액 계산',
     'ctaHeading': '실제로 이전하는 증여액을 넣으세요',
     'ctaDescription': '당첨금 총액 대신 가족에게 실제로 증여할 금액, 증여 관계, 과거 증여·공제 조건을 입력해 예상 세액을 비교합니다. 공동구매 인정과 공제 자격은 자동 '
                       '판정하지 않습니다.',
     'related': [('/blog/parent-support-living-expenses-gift-tax.html',
                  '부모님 생활비·용돈 증여세 — 같은 가족 송금도 실제 사용처에 따라 달라지는 기준을 확인하세요')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '장기수선충당금_반환_납부확인서_이사정산_계산',
     'slug': 'long-term-repair-reserve-refund',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-11-18',
     'readMin': 8,
     'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission',
     'ctaLabel': '새집 중개보수 상한 계산',
     'ctaHeading': '이사 때 받을 돈과 나갈 돈을 구분하세요',
     'ctaDescription': '장기수선충당금 반환액은 납부확인서·정산 내역으로 확인하고, 새집 계약 때 별도로 나갈 중개보수 상한을 비교합니다. 이 계산기는 반환액이나 반환 권리를 '
                       '계산하지 않습니다.',
     'related': [('/blog/commission-calculation-method.html',
                  '부동산 복비 계산법 — 매매·전세·월세의 중개보수 상한과 거래금액을 함께 확인하세요')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '동물병원비_예방접종_미용_부가세_계산',
 'slug': 'pet-vet-bill-vat',
 'category': 'income',
 'categoryLabel': '소득·세금',
 'date': '2026-11-18',
 'readMin': 4,
 'ctaHref': 'https://taxcalc.co.kr/#income/vat',
 'ctaLabel': '부가세 계산하기',
 'ctaHeading': '과세 품목의 공급가액으로 계산해 보세요',
 'ctaDescription': '일반과세에서 미용 공급가액 5만 원과 매입액 0원을 넣으면 매출세액 5,000원을 확인할 수 있습니다.',
 'related': [('/blog/cash-receipt-phone-registration.html',
              '현금영수증 휴대전화번호 등록과 결제 내역 조회 방법')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '폐업_신규가맹점_카드수수료_환급_조회',
 'slug': 'closed-merchant-card-fee-refund',
 'category': 'income',
 'categoryLabel': '소득·세금',
 'date': '2026-11-18',
 'readMin': 4,
 'ctaHref': 'https://taxcalc.co.kr/#income/vat',
 'ctaLabel': '부가세 계산하기',
 'ctaHeading': '폐업 정산 때 부가세도 따로 확인하세요',
 'ctaDescription': '과세 매출과 매입을 바탕으로 부가세를 가늠할 수 있습니다. 카드수수료 차액은 가맹점 조회 내역에서 '
                   '확인하세요.',
 'related': [('/blog/november-health-insurance-after-closure.html',
              '폐업 후 지역건강보험료 소득 조정과 정산 방법')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '자동차채권_공채할인_만기_환급조회',
 'slug': 'vehicle-bond-refund',
 'category': 'vehicle',
 'categoryLabel': '자동차',
 'date': '2026-11-19',
 'readMin': 4,
 'ctaHref': 'https://taxcalc.co.kr/#vehicle/acquisition',
 'ctaLabel': '자동차 취득세 계산하기',
 'ctaHeading': '차를 등록할 때의 취득세 예상액',
 'ctaDescription': '차량 조건으로 취득세를 가늠하고, 보유한 공채의 상환액은 취급 은행에서 확인하세요.',
 'related': [('/blog/vehicle-tax-sale-refund.html',
              '자동차세 연납 후 차를 팔았을 때 일할 환급액 계산')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '승진_신용대출_금리인하요구권_이자계산',
 'slug': 'promotion-loan-rate-cut',
 'category': 'loan',
 'categoryLabel': '대출',
 'date': '2026-11-21',
 'readMin': 4,
 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator',
 'ctaLabel': '대출이자 계산하기',
 'ctaHeading': '내 대출의 남은 이자 비교하기',
 'ctaDescription': '동일한 잔액·기간·상환 방식을 입력하고 금리만 바꿔 총이자 차이를 확인하세요.',
 'related': [('/blog/dsr-calculation-guide.html',
              'DSR 계산 방법과 연소득 대비 원리금 상환 부담')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '신용대출_계약철회_중도상환_비용계산',
 'slug': 'loan-withdrawal',
 'showThumbnail': True,
 'category': 'loan',
 'categoryLabel': '대출',
 'date': '2026-11-22',
 'readMin': 4,
 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator',
 'ctaLabel': '대출이자 계산하기',
 'ctaHeading': '대출을 유지하면 이자는 얼마나 남을까?',
 'ctaDescription': '잔액과 남은 기간을 넣어 앞으로 낼 이자와 월 상환액을 확인하세요.',
 'related': [('/blog/promotion-loan-rate-cut.html',
              '대출을 유지할 때 승진 후 금리인하요구권으로 줄일 수 있는 이자')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '에너지바우처_겨울_요금차감_2026',
 'slug': 'energy-voucher-2026',
 'showThumbnail': True,
 'category': 'other',
 'categoryLabel': '생활 경제',
 'date': '2026-11-28',
 'readMin': 4,
 'ctaHref': 'https://www.energyv.or.kr/info/energyv_smu.do',
 'ctaLabel': '에너지바우처 모의계산',
 'ctaHeading': '우리 세대의 신청 요건 확인하기',
 'ctaDescription': '한국에너지공단의 모의계산에서 소득과 세대원 특성을 확인하세요.',
 'related': [('/blog/earned-income-tax-credit-2026-payment.html',
              '가구 소득에 따른 2026년 근로장려금 지급 기준')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '문화누리카드_잔액_연말취소_2026',
 'slug': 'culture-nuri-card-balance-2026',
 'showThumbnail': True,
 'category': 'other',
 'categoryLabel': '생활 경제',
 'date': '2026-11-29',
 'readMin': 4,
 'ctaHref': 'https://m.mnuri.kr/card/confirmBalance/cardIssue_step01.do',
 'ctaLabel': '문화누리카드 잔액 조회',
 'ctaHeading': '카드에 남은 지원금을 확인하세요',
 'ctaDescription': '문화누리카드 공식 누리집에서 본인인증 후 사용내역과 잔액을 볼 수 있습니다.',
 'related': [('/blog/energy-voucher-2026.html',
              '겨울 난방비 지원금 확인하기 · 에너지바우처 신청과 고지서 차감액')],
 'relatedHeading': '함께 읽으면 좋은 글',
 'customHtml': False},
    {'file': '12월_자동차세_고지서_납부조회_2026',
     'slug': 'december-vehicle-tax-payment-2026',
     'showThumbnail': True,
     'category': 'vehicle',
     'categoryLabel': '자동차 세금',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': '/vehicle/vehicle-tax.html',
     'ctaLabel': '자동차세 계산기',
     'ctaHeading': '내 차의 예상 연간 자동차세를 확인하세요',
     'ctaDescription': '차종·배기량·차령으로 계산한 예상액입니다. 실제 고지액과 납부 여부는 위택스 또는 서울시 이택스에서 확인하세요.',
     'related': [['/blog/vehicle-tax-overdue.html', '납부기한이 지난 자동차세의 미납 조회와 납부'],
                 ['/blog/vehicle-tax-sale-refund.html', '연납 후 차를 팔았을 때 자동차세 일할 정산과 환급']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '연말정산_안경_구입비_2026',
     'slug': 'eyeglasses-tax-credit-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': '/income/employment.html',
     'ctaLabel': '연말정산 계산기',
     'ctaHeading': '총급여와 공제를 넣어 연말정산 예상액을 확인하세요',
     'ctaDescription': '총급여와 소득·세액공제를 반영한 예상액입니다. 의료비에 넣을 안경 구입비는 사용자별 한도와 증빙을 확인하세요.',
     'related': [['/blog/medical-expense-tax-credit-3-percent.html', '총급여 3% 기준과 실손보험금 차감 방식']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국가장학금_1차_가구원동의_2027',
     'slug': 'national-scholarship-first-application-2027',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://www.kosaf.go.kr/ko/scholar.do?hmNavi=JH%2C02%2C00%2C00&pg=scholarship_submain01',
     'ctaLabel': '한국장학재단 국가장학금 확인',
     'ctaHeading': '신청현황과 남은 절차를 확인하세요',
     'ctaDescription': '한국장학재단에서 국가장학금 신청현황, 가구원 동의, 서류제출 안내를 확인할 수 있습니다.',
     'related': [['/blog/education-tax-credit-university-900.html',
                  '등록금에서 장학금을 뺀 뒤 교육비 세액공제를 계산하는 방법']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국세환급금_미수령_상세조회_2026',
     'slug': 'national-tax-refund-lookup-2026',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://www.hometax.go.kr/',
     'ctaLabel': '홈택스에서 환급 상태 조회',
     'ctaHeading': '국세청 홈택스에서 실제 지급 내역을 확인하세요',
     'ctaDescription': '로그인한 뒤 납부·고지·환급 메뉴에서 환급금 상세조회를 선택하세요.',
     'related': [['/blog/vat-refund-output-input-tax.html', '부가가치세 환급 예상액과 일반·조기 환급 시기']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '종부세_납부유예_1주택_신청_2026',
     'slug': 'comprehensive-property-tax-deferral-2026',
     'showThumbnail': True,
     'category': 'real-estate',
     'categoryLabel': '부동산 세금',
     'date': '2026-11-29',
     'readMin': 5,
     'ctaHref': 'https://taxcalc.co.kr/#real-estate/comprehensive',
     'ctaLabel': '주택분 종부세 예상액 계산하기',
     'ctaHeading': '보유 조건에 따른 예상 종부세를 계산해 보세요',
     'ctaDescription': '유예 대상과 실제 납부액은 올해 고지서와 세무서의 허가 통지에서 확인하세요.',
     'related': [['/blog/comprehensive-property-tax-installment.html',
                  '종부세 분납 기준과 농특세 계산 — 12월에 낼 금액과 분납액을 구분합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '산후조리원비_연말정산_200만원_계산_2026',
     'slug': 'postpartum-care-tax-credit-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득세와 연말정산 예상액 확인',
     'ctaHeading': '총급여와 연말정산 예상세액을 확인하세요',
     'ctaDescription': '계산 결과는 예상액입니다. 최종 공제액은 실제 의료비와 연말정산 자료를 기준으로 확인하세요.',
     'related': [['/blog/medical-expense-tax-credit-3-percent.html', '의료비 세액공제 계산 — 총급여 3%와 실손보험금 차감 순서를 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '출산입양_세액공제_둘째_2026',
     'slug': 'birth-adoption-tax-credit-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득과 예상 세액 확인',
     'ctaHeading': '부부의 예상 세액을 각각 확인하세요',
     'ctaDescription': '계산기에서는 예상 세액을 확인하고 출산·입양 공제는 실제 연말정산 신고서에 반영하세요.',
     'related': [['/blog/dual-income-year-end-deductions.html', '맞벌이 부부 연말정산 공제 배분 — 자녀, 의료비와 카드 공제를 함께 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '수능원서비_대학전형료_연말정산_2026',
     'slug': 'csat-application-fee-tax-credit-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득과 예상 세액 확인',
     'ctaHeading': '교육비 공제를 반영한 소득세를 비교하세요',
     'ctaDescription': '원서비 영수증과 반환 내역으로 확정한 교육비를 입력하고 예상 세액을 확인하세요.',
     'related': [['/blog/education-tax-credit-university-900.html',
                  '대학생 자녀 교육비 공제 — 입학 후 등록금의 한도와 장학금 차감 순서를 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '기부금_이월공제_10년_2026',
     'slug': 'donation-tax-credit-carryforward-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득세 예상액 확인',
     'ctaHeading': '올해 근로소득세의 예상액을 확인하세요',
     'ctaDescription': '간이 계산기는 이월기부금의 연도별 한시 공제율을 구분하지 않습니다. 이월잔액은 회사 연말정산이나 홈택스 명세서에서 확인하세요.',
     'related': [['/blog/gohyang-donation-tax-credit.html', '고향사랑기부금 계산 — 이월이 안 되는 기부금의 별도 공제율과 답례품을 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '생계급여_2027_1인가구_소득인정액',
     'slug': 'livelihood-benefit-eligibility-2027',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-11-29',
     'readMin': 4,
     'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/',
     'ctaLabel': '복지로에서 국민기초생활보장 모의계산 찾기',
     'ctaHeading': '가구원 수와 소득·재산을 확인하세요',
     'ctaDescription': '복지로 복지서비스 메뉴에서 국민기초생활보장 모의계산을 선택하고 적용 연도를 확인하세요. 실제 지원 여부는 행정복지센터 신청과 조사로 결정합니다.',
     'related': [['/blog/energy-voucher-2026.html', '에너지바우처 신청과 겨울 난방비 — 별도 세대원 요건과 요금 차감 방법을 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '최저시급_2027_월급_주휴수당',
     'slug': 'minimum-wage-monthly-pay-2027',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-30',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage',
     'ctaLabel': '시급을 직접 입력해 근무시간별 급여 계산',
     'ctaHeading': '시급 10,700원으로 근무시간을 비교하세요',
     'ctaDescription': '계산기의 기본 최저임금 표시는 2026년 기준입니다. 2027년 예시를 확인하려면 시급 10,700원을 직접 입력하세요.',
     'related': [['/blog/salary-take-home.html', '급여명세서의 공제 항목 — 세전 월급과 통장 입금액이 다른 이유를 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국민연금_보험료율_2027_직장인_지역가입자',
     'slug': 'national-pension-contribution-rate-2027',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-11-30',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/insurance',
     'ctaLabel': '4대보험 계산기에서 2026년 공제액 확인',
     'ctaHeading': '올해 급여명세서와 이번 인상분을 비교하세요',
     'ctaDescription': '계산기는 2026년 보험료율을 사용합니다. 2027년 국민연금 예상액은 위의 5% 또는 10%를 해당 기준소득월액에 적용하세요.',
     'related': [['/blog/national-pension-catchup-tax-deduction.html',
                  '국민연금 추납 소득공제 — 과거 기간의 보험료를 납부했을 때 적용되는 연말정산 기준입니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {
        'file': '배당락일_2026_배당기준일_매수일',
        'slug': 'dividend-record-date-2026',
        'showThumbnail': True,
        'category': 'finance',
        'categoryLabel': '금융 세금',
        'date': '2026-11-30',
        'readMin': 4,
        'ctaHref': 'https://taxcalc.co.kr/#stocks/dividend',
        'ctaLabel': '국내 배당 예상 실수령액 계산',
        'ctaHeading': '주당 배당액을 확인했다면 세후 금액을 계산하세요',
        'ctaDescription': '배당 대상 주식 수에 주당 배당액을 곱해 연간 예상 총액을 입력하세요. 일반 과세 배당의 세금 추정치이며 종목별 배당기준일은 공시에서 확인합니다.',
        'related': [['/blog/dividend-health-insurance-dependent.html', '배당금과 건강보험 피부양자 기준 — 배당소득에 더해 공단이 확인하는 소득·재산 요건을 설명합니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '전세보증금반환보증_보증료_지원_2026',
        'slug': 'jeonse-guarantee-fee-support-2026',
        'showThumbnail': True,
        'category': 'real-estate',
        'categoryLabel': '부동산',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission',
        'ctaLabel': '전세 중개보수 상한 계산',
        'ctaHeading': '보증료와 별도로 전세 중개보수를 확인하세요',
        'ctaDescription': '전세 보증금과 주택 유형을 입력하면 중개보수의 법정 상한을 추정할 수 있습니다.',
        'related': [['/blog/jeonse-loan-principal-interest-deduction.html', '전세대출 원리금 소득공제 — 지자체 보증료 지원과 별개로, 전세대출 상환액을 연말정산에 반영하는 요건입니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '장기요양보험료율_2027_건강보험료_직장인_계산',
        'slug': 'long-term-care-insurance-rate-2027',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-11-30',
        'readMin': 4,
        'ctaHref': 'https://taxcalc.co.kr/#income/insurance',
        'ctaLabel': '2026년 4대보험 공제액 계산',
        'ctaHeading': '올해 급여 공제액을 기준으로 비교하세요',
        'ctaDescription': '계산기는 2026년 보험료율을 사용합니다. 2027년 장기요양보험료의 경우 건강보험 본인부담액에 13.90%를 적용해 비교하세요.',
        'related': [['/blog/national-pension-contribution-rate-2027.html', '2027년 국민연금 보험료율 — 같은 급여명세서에서 따로 확인할 국민연금 본인부담 예시입니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '배우자_출산휴가_20일_예정일_50일전_2026',
        'slug': 'spouse-childbirth-leave-2026',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/employment',
        'ctaLabel': '출산한 해 연말정산 추정',
        'ctaHeading': '출산한 해에는 자녀 세액공제도 확인하세요',
        'ctaDescription': '계산기는 근로소득 연말정산을 추정합니다. 출산휴가 기간과 고용보험 급여는 회사와 고용24에서 별도로 확인하세요.',
        'related': [['/blog/birth-adoption-tax-credit-2026.html', '출산·입양 세액공제 — 출산한 해의 공제 금액과 맞벌이 부부의 적용 사례입니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '연말정산_장애인공제_장애인증명서_200만원_2026',
        'slug': 'year-end-tax-disability-deduction-2026',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/employment',
        'ctaLabel': '근로소득 연말정산과 기본공제 추정',
        'ctaHeading': '가족 기본공제부터 비교하세요',
        'ctaDescription': '부양가족에 따른 기본공제 영향을 추정합니다. 장애인 추가공제는 자동 반영하지 않으니 회사의 연말정산 신고에서 별도로 확인하세요.',
        'related': [['/blog/parent-dependent-deduction-pension.html', '부모님 인적공제와 국민연금 — 연금 수령액과 부양가족 소득금액의 차이를 확인합니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '퇴사_건강보험_임의계속가입_신청기한_보험료',
        'slug': 'health-insurance-continuation-after-resignation',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/insurance',
        'ctaLabel': '2026년 직장인 건강보험료 계산',
        'ctaHeading': '퇴직 전 보험료 항목부터 대조하세요',
        'ctaDescription': '4대보험 계산기는 2026년 직장인 기준입니다. 지역가입 및 임의계속가입의 실제 고지액은 국민건강보험공단에서 확인하세요.',
        'related': [['/blog/dividend-health-insurance-dependent.html', '배당금과 건강보험 피부양자 기준 — 퇴사 후 가족 피부양자를 함께 검토할 때 소득과 재산 요건을 구분합니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '연말정산_부양가족_자료제공동의_성년자녀_2026',
        'slug': 'year-end-tax-dependent-data-consent-2026',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/employment',
        'ctaLabel': '연말정산 공제 영향 비교',
        'ctaHeading': '기본공제를 반영했을 때 세액을 추정해 보세요',
        'ctaDescription': '공제 대상 가족 수를 바꿔 계산 결과를 비교할 수 있습니다. 실제 공제는 가족의 요건과 회사 신고 내용을 확인하세요.',
        'related': [['/blog/dual-income-year-end-deductions.html', '맞벌이 부부 연말정산 공제 배분 — 자녀 공제와 의료비를 어느 쪽에 반영할지 계산합니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '청년도약계좌_중도해지_3년_정부기여금_2026',
        'slug': 'youth-leap-account-early-withdrawal-2026',
        'showThumbnail': True,
        'category': 'finance',
        'categoryLabel': '금융·투자',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/interest-dividend',
        'ctaLabel': '일반 적금의 이자소득세 비교',
        'ctaHeading': '예상 이자로 일반 과세 시 세후 금액을 계산해 보세요',
        'ctaDescription': '계산기는 일반 이자 과세를 추정합니다. 청년도약계좌의 비과세 여부와 정부기여금은 가입 은행에 확인하세요.',
        'related': [['/blog/isa-maturity-renewal-rejoin.html', 'ISA 만기·해지·재가입 비교 — 다른 금융상품의 3년 기준과 해지 시 세금을 비교할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '현금영수증_의무발행_자진발급_5일_2026',
        'slug': 'cash-receipt-mandatory-issuance-2026',
        'showThumbnail': True,
        'category': 'business',
        'categoryLabel': '사업 세금',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/vat',
        'ctaLabel': '부가가치세 계산기 열기',
        'ctaHeading': '부가세를 포함한 거래금액을 확인하세요',
        'ctaDescription': '매출세액과 부가세 계산 구조를 확인할 수 있습니다. 의무발급 여부는 실제 거래금액과 업종을 적용해 판단하세요.',
        'related': [['/blog/cash-receipt-phone-registration.html', '현금영수증 휴대전화번호 등록과 누락 확인 — 소비자가 무기명 발급분을 본인 거래로 등록하는 순서를 확인합니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '자영업자_실업급여_폐업_매출감소_2026',
        'slug': 'self-employed-unemployment-benefit-closure-2026',
        'showThumbnail': True,
        'category': 'business',
        'categoryLabel': '사업 세금',
        'date': '2026-11-30',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/insurance',
        'ctaLabel': '재취업 후 월급의 4대보험 추정',
        'ctaHeading': '재취업 시 월급의 공제액을 확인하세요',
        'ctaDescription': '4대보험 계산기는 일반 직장인의 급여 공제액을 추정합니다. 자영업자 구직급여는 고용24 모의계산을 확인하세요.',
        'related': [['/blog/closed-merchant-card-fee-refund.html', '폐업 후 카드수수료 환급 조건 — 신규 가맹점의 수수료 차액 환급 여부를 확인할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '퇴직금_중간정산_전세보증금_신청기한_2026',
        'slug': 'severance-interim-payment-jeonse-deposit-2026',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-12-01',
        'readMin': 5,
        'ctaHref': 'https://taxcalc.co.kr/#income/severance',
        'ctaLabel': '퇴직금 계산기로 세전 예상액 비교',
        'ctaHeading': '정산 시점까지의 퇴직금 규모를 확인하세요',
        'ctaDescription': '평균임금과 산정 기간으로 세전 예상액을 추정합니다. 실제 중간정산 금액과 세후 수령액은 회사에 확인하세요.',
        'related': [['/blog/severance-pay-guide.html', '퇴직금 계산과 실수령액 — 평균임금 산정과 퇴직소득세에 따라 세후 금액이 어떻게 달라지는지 확인할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '자동차세_연납_할인_1월_월별계산_2027',
        'slug': 'vehicle-tax-annual-prepayment-discount',
        'showThumbnail': True,
        'category': 'vehicle',
        'categoryLabel': '자동차 세금',
        'date': '2026-12-01',
        'readMin': 5,
        'ctaHref': '/vehicle/vehicle-tax.html',
        'ctaLabel': '자동차세 계산기로 연간 예상액 확인',
        'ctaHeading': '내 차의 연간 자동차세를 확인하세요',
        'ctaDescription': '차종과 배기량, 차령으로 계산한 예상액입니다. 실제 연납 공제액과 납부액은 고지서에서 확인하세요.',
        'related': [['/blog/vehicle-tax-sale-refund.html', '자동차세 연납 후 차를 팔았다면 이전등록일 기준 일할 정산과 환급을 확인할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '신생아_전기세_감면_30퍼센트_이사_2026',
        'slug': 'newborn-electricity-bill-discount',
        'showThumbnail': True,
        'category': 'other',
        'categoryLabel': '생활 경제',
        'date': '2026-12-01',
        'readMin': 4,
        'ctaHref': 'https://taxcalc.co.kr/#income/salary',
        'ctaLabel': '연봉 실수령액 계산기',
        'ctaHeading': '출산 후 월 생활비를 계산하고 있다면',
        'ctaDescription': '전기요금은 할인 적용 후 금액으로 적고, 급여 실수령액은 세금과 4대보험을 반영한 월 예상액으로 비교하세요.',
        'related': [['/blog/energy-voucher-2026.html', '에너지바우처는 신청 요건을 충족하면 전기나 난방 요금을 차감받을 수 있습니다.'],
                    ['/blog/birth-adoption-tax-credit-2026.html', '태어난 해 연말정산에서 자녀 순서에 따른 출산·입양 세액공제액을 확인할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '중고차_소득공제_10퍼센트_현금영수증_2026',
        'slug': 'used-car-income-deduction',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-12-01',
        'readMin': 4,
        'ctaHref': 'https://taxcalc.co.kr/#income/employment',
        'ctaLabel': '근로소득세·연말정산 계산기로 이동',
        'ctaHeading': '올해 급여와 기납부세액을 확인하세요',
        'ctaDescription': '계산기는 입력한 공제로 정산 흐름을 살펴보는 도구입니다. 중고차 구입 사용액과 공제 반영은 홈택스 자료로 확인하세요.',
        'related': [['/blog/credit-card-deduction-25-percent.html', '일반 카드 공제에서 총급여 25% 기준과 결제 수단별 공제율을 함께 확인할 수 있습니다.'],
                    ['/blog/cash-receipt-phone-registration.html', '등록된 발급번호와 발급 내역을 대조해 현금영수증 누락 원인을 확인할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '보청기_연말정산_부모님_의료비_영수증_2026',
        'slug': 'hearing-aid-year-end-tax-credit',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-12-01',
        'readMin': 4,
        'ctaHref': 'https://taxcalc.co.kr/#income/employment',
        'ctaLabel': '연말정산 계산기로 예상액 확인',
        'ctaHeading': '보청기를 포함한 연간 의료비를 다시 확인하세요',
        'ctaDescription': '총급여와 직접 부담한 의료비를 입력해 예상 정산액을 확인하세요. 보청기 항목과 가족 요건은 실제 증빙으로 대조합니다.',
        'related': [['/blog/medical-expense-tax-credit-3-percent.html', '의료비 세액공제에서 총급여 3%의 적용 순서와 실손보험금 차감 방식을 확인합니다.'],
                    ['/blog/eyeglasses-tax-credit-2026.html', '같이 구입한 안경이나 콘택트렌즈의 별도 한도와 조회 방법을 살펴볼 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '자녀세액공제_9세_2017년생_공제액_2026',
        'slug': 'child-tax-credit-age-2026',
        'showThumbnail': True,
        'category': 'labor',
        'categoryLabel': '근로 세금',
        'date': '2026-12-01',
        'readMin': 4,
        'ctaHref': 'https://taxcalc.co.kr/#income/salary',
        'ctaLabel': '연봉 실수령액 계산기',
        'ctaHeading': '올해 급여와 원천징수액도 함께 확인하세요',
        'ctaDescription': '계산기에서 월 실수령액을 참고하고, 2026년 자녀세액공제 금액은 실제 연말정산 신고서에서 확인하세요.',
        'related': [['/blog/birth-adoption-tax-credit-2026.html', '2026년에 출산하거나 입양 신고한 자녀의 별도 공제를 확인할 수 있습니다.'],
                    ['/blog/dual-income-year-end-deductions.html', '맞벌이 가정의 가족 공제 배분과 중복 여부를 확인할 수 있습니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {
        'file': '전기차_자동차세_13만원_경차_비교_2026',
        'slug': 'electric-car-tax-vs-small-car',
        'showThumbnail': True,
        'category': 'vehicle',
        'categoryLabel': '자동차 세금',
        'date': '2026-12-01',
        'readMin': 4,
        'ctaHref': '/vehicle/vehicle-tax.html',
        'ctaLabel': '자동차세 계산기로 예상액 비교',
        'ctaHeading': '배기량과 차령에 따른 자동차세를 확인하세요',
        'ctaDescription': '전기차 옵션과 기존 차의 예상 연간 총액을 비교하세요. 실제 부과액과 납부 여부는 고지서에서 확인합니다.',
        'related': [['/blog/vehicle-tax-annual-prepayment-discount.html', '연간 자동차세를 미리 낼 때 신청 월별 공제액을 확인할 수 있습니다.'],
                    ['/blog/vehicle-tax-sale-refund.html', '연납한 차를 팔았을 때 이전등록일 기준 정산과 환급을 확인합니다.']],
        'relatedHeading': '함께 읽으면 좋은 글',
        'customHtml': False,
    },
    {'file': '교복비_연말정산_50만원_2026',
     'slug': 'school-uniform-tax-credit-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-01',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득과 예상 세액 확인',
     'ctaHeading': '교육비 세액공제를 반영해 보세요',
     'ctaDescription': '학생별 교복비와 교육비 한도를 적용한 뒤 근로소득 계산기에서 예상 소득세를 확인하세요.',
     'related': [['/blog/csat-application-fee-tax-credit-2026.html',
                  '수능 응시료와 대학 입학전형료가 교육비로 인정되는 범위를 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '온누리상품권_소득공제_충전_결제_2026',
     'slug': 'onnuri-gift-card-income-deduction-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-01',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득세 계산기 열기',
     'ctaHeading': '카드 등 소득공제가 반영된 세금을 비교하세요',
     'ctaDescription': '카드 등 소득공제액을 연말정산 자료에서 먼저 확인한 뒤 근로소득세 계산기를 참고하세요. 가맹점의 공제 분류는 별도로 확인해야 합니다.',
     'related': [['/blog/credit-card-deduction-25-percent.html',
                  '총급여 25% 최저사용금액과 카드 종류별 공제 계산을 예시로 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국민내일배움카드_자부담_훈련비_2026',
     'slug': 'national-training-card-copay-2026',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-01',
     'readMin': 4,
     'ctaHref': 'https://www.work24.go.kr/hr/a/a/1100/trnnCrsInf.do',
     'ctaLabel': '고용24 훈련과정 검색 열기',
     'ctaHeading': '들을 과정의 자비부담액을 확인하세요',
     'ctaDescription': '희망 과정과 회차를 찾은 뒤 자비부담액보기에서 본인 유형을 선택하세요.',
     'related': [['/blog/sme-employee-income-tax-reduction.html',
                  '훈련 후 중소기업 취업을 준비한다면 취업자 소득세 감면의 적용 요건을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '실업크레딧_국민연금_본인부담_신청기한_2026',
     'slug': 'unemployment-pension-credit-2026',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-01',
     'readMin': 4,
     'ctaHref': 'https://www.nps.or.kr/pnsinfo/ntpsklg/getOHAF0097M0.do',
     'ctaLabel': '국민연금공단 안내 확인',
     'ctaHeading': '실업크레딧 신청과 가입기간을 확인하세요',
     'ctaDescription': '공단 안내에서 수급 종료일 기준 신청 기한과 본인부담금 납부 절차를 확인하세요.',
     'related': [['/blog/national-pension-catchup-tax-deduction.html',
                  '과거의 납부예외 기간을 채우는 국민연금 추납의 기준과 서류를 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '예금자보호_한도_1억원_이자_2026',
     'slug': 'deposit-insurance-limit-interest-2026',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-02',
     'readMin': 4,
     'ctaHref': 'https://www.fsc.go.kr/po020201/84975',
     'ctaLabel': '금융위원회 예금보호 안내 확인',
     'ctaHeading': '내 예금의 상품과 금융회사를 확인하세요',
     'ctaDescription': '금융위원회 문답에서 예·적금, 외화예금과 별도 보호 대상의 적용 기준을 확인하세요.',
     'related': [['/blog/isa-maturity-renewal-rejoin.html',
                  'ISA의 만기연장·해지·재가입 시점에 따라 달라지는 조건을 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '도시가스_캐시백_절감률_신청_2026',
     'slug': 'city-gas-cashback-2026',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-02',
     'readMin': 4,
     'ctaHref': 'https://k-gascashback.or.kr/ko/',
     'ctaLabel': 'K-가스캐시백 신청 정보 확인',
     'ctaHeading': '고지서에서 고객식별번호를 확인하세요',
     'ctaDescription': '계정을 확인하기 전에 최근 고지서의 도시가스사와 고객식별번호를 준비하세요.',
     'related': [['/blog/energy-voucher-2026.html',
                  '겨울 난방비를 지원하는 에너지바우처의 세대원 조건과 고지서 차감 방법을 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '학자금대출_상환_연말정산_세액공제_2026',
     'slug': 'student-loan-repayment-tax-credit-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-02',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '근로소득세 계산기 열기',
     'ctaHeading': '교육비 세액공제 전후를 비교하세요',
     'ctaDescription': '상환 증명서에 표시된 공제 대상액을 교육비 지출에 넣고 세액 차이를 확인하세요.',
     'related': [['/blog/education-tax-credit-university-900.html',
                  '부모의 대학생 자녀 교육비를 계산할 때 장학금과 등록금 대출을 구분하는 방법입니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '폐업_부가세_신고기한_12월_잔존재화_2026',
     'slug': 'business-closure-vat-deadline-2026',
     'showThumbnail': True,
     'category': 'business',
     'categoryLabel': '사업 세금',
     'date': '2026-12-02',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/vat',
     'ctaLabel': '부가가치세 계산기 열기',
     'ctaHeading': '마지막 신고의 매출세액과 매입세액을 비교하세요',
     'ctaDescription': '확인한 과세 매출과 공제 가능한 매입의 공급가액을 넣으세요. 잔존재화의 과세대상과 공급가액은 별도로 확인해야 합니다.',
     'related': [['/blog/vat-refund-output-input-tax.html',
                  '공제 가능한 매입세액이 매출세액보다 큰 경우 환급 계산과 확인 순서를 살펴봅니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '퇴직금_IRP_이전_300만원_55세_2026',
     'slug': 'severance-irp-payment-exceptions-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-02',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/severance',
     'ctaLabel': '퇴직금 계산기 열기',
     'ctaHeading': '세전 퇴직금을 먼저 확인하세요',
     'ctaDescription': '근속기간과 임금을 입력해 세전 퇴직금을 추정하고 회사의 퇴직급여 명세서와 대조하세요.',
     'related': [['/blog/severance-interim-payment-jeonse-deposit-2026.html',
                  '퇴직 전 전세보증금으로 퇴직금 중간정산을 신청할 수 있는 요건과 시점을 정리합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '통신비_미환급금_조회_번호이동_2026',
     'slug': 'telecom-unclaimed-refund-2026',
     'showThumbnail': True,
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-02',
     'readMin': 4,
     'ctaHref': 'https://www.smartchoice.or.kr/smc/service/refund.do',
     'ctaLabel': '스마트초이스에서 미환급액 조회',
     'ctaHeading': '번호이동 전 통신요금 정산 내역을 확인하세요',
     'ctaDescription': '해지 당시 가입 명의와 통신사 정보를 준비하면 비회원으로 미환급액을 조회할 수 있습니다.',
     'related': [['/blog/national-tax-refund-lookup-2026.html',
                  '통신비와 별개로 홈택스에서 받지 못한 국세환급금을 확인할 수 있습니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {"file": "연말정산_경정청구_5년_홈택스_신청_2026",
     "slug": "year-end-tax-correction-2026",
     "showThumbnail": True,
     "category": "labor",
     "categoryLabel": "근로 세금",
     "date": "2026-12-02",
     "readMin": 5,
     "ctaHref": "/income/employment.html",
     "ctaLabel": "근로소득세·연말정산 계산기 열기",
     "ctaHeading": "공제 반영 전후 세액을 비교하세요",
     "ctaDescription": "올해의 예상 세액을 비교하는 도구입니다. 이전 귀속분의 경정청구는 홈택스에서 해당 연도의 세액을 확인하세요.",
     "related": [["/blog/monthly-rent-tax-credit-8m-refund.html",
                  "빠진 항목이 월세라면 공제 요건, 한도와 서류부터 확인하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},
    {"file": "국민연금_임의계속가입_60세_120개월_2026",
     "slug": "national-pension-continued-coverage-2026",
     "showThumbnail": True,
     "category": "labor",
     "categoryLabel": "근로 세금",
     "date": "2026-12-02",
     "readMin": 5,
     "ctaHref": "https://www.nps.or.kr/elctcvlcpt/comm/getOHAC0000M5.do?menuId=MN24001069",
     "ctaLabel": "국민연금공단 임의계속가입 안내 보기",
     "ctaHeading": "공단에서 가입기간과 신청 방법을 확인하세요",
     "ctaDescription": "공단 상담을 통해 인정 가입기간, 납부 가능한 기간과 월 보험료를 확인하세요.",
     "related": [["/blog/national-pension-catchup-tax-deduction.html",
                  "추납할 수 있는 기간이 있다면 언제 낸 보험료를 소득공제로 반영하는지 확인하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},
    {"file": "조기재취업수당_조건_남은일수_월급300만원_2026",
     "slug": "early-reemployment-allowance-2026",
     "showThumbnail": True,
     "category": "labor",
     "categoryLabel": "근로 세금",
     "date": "2026-12-02",
     "readMin": 5,
     "ctaHref": "https://www.work24.go.kr/cm/main.do?pageIndex=29",
     "ctaLabel": "고용24에서 취업촉진수당 메뉴 보기",
     "ctaHeading": "고용24에서 청구 메뉴와 내 지급 내역을 확인하세요",
     "ctaDescription": "재취업 전날 기준 남은 일수와 구직급여일액을 확인해 수당을 계산하세요.",
     "related": [["/blog/unemployment-pension-credit-2026.html",
                  "실업 기간의 국민연금 실업크레딧 신청기한과 본인부담 보험료를 확인하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},
    {"file": "본인부담상한제_병원비_환급액_계산_2026",
     "slug": "health-insurance-out-of-pocket-cap-2026",
     "showThumbnail": True,
     "category": "other",
     "categoryLabel": "생활 금융",
     "date": "2026-12-02",
     "readMin": 4,
     "ctaHref": "https://www.nhis.or.kr/nhis/minwon/retrieveHwangub.do",
     "ctaLabel": "국민건강보험 환급금 조회하기",
     "ctaHeading": "공단에서 진료연도와 지급 내역을 확인하세요",
     "ctaDescription": "본인 인증 후 본인부담상한액 초과금과 신청 가능한 금액을 확인하세요.",
     "related": [["/blog/medical-expense-tax-credit-3-percent.html",
                  "병원비를 연말정산에 넣기 전에 보험금 등으로 보전받은 금액을 확인하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},
    {"file": "두루누리_사회보험료_지원조건_계산_2026",
     "slug": "durunuri-insurance-support-2026",
     "showThumbnail": True,
     "category": "labor",
     "categoryLabel": "근로 세금",
     "date": "2026-12-02",
     "readMin": 4,
     "ctaHref": "https://insurancesupport.or.kr/cal_normal/calc_step1.php",
     "ctaLabel": "두루누리 공식 근로자 계산기 열기",
     "ctaHeading": "보험별 산정 기준으로 월 지원액을 확인하세요",
     "ctaDescription": "근로자 수와 가입 이력부터 확인하고, 신고된 보험료 산정 기준을 적용하세요.",
     "related": [["/blog/national-pension-contribution-rate-2027.html",
                  "국민연금 기본 부담률이 2027년에 어떻게 바뀌는지 월 소득별로 비교하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},
    {"file": "부녀자공제_소득조건_한부모공제_2026",
     "slug": "women-tax-deduction-income-2026",
     "showThumbnail": True,
     "category": "labor",
     "categoryLabel": "근로 세금",
     "date": "2026-12-02",
     "readMin": 4,
     "ctaHref": "https://taxcalc.co.kr/income/employment.html",
     "ctaLabel": "연말정산 계산 흐름 보기",
     "ctaHeading": "원천징수영수증에서 총급여와 근로소득금액을 확인하세요",
     "ctaDescription": "연말정산 계산기는 일반적인 세액 추정에 참고하고, 부녀자·한부모 추가공제는 신고서에서 따로 확인하세요.",
     "related": [["/blog/year-end-tax-dependent-data-consent-2026.html",
                  "부양가족의 간소화 자료를 조회하려면 홈택스 자료제공동의 절차를 확인하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},
    {"file": "근로장려금_반기_12월_지급일_상반기_2026",
     "slug": "eitc-half-year-december-payment-2026",
     "showThumbnail": True,
     "category": "labor",
     "categoryLabel": "근로 세금",
     "date": "2026-12-02",
     "readMin": 4,
     "ctaHref": "https://www.hometax.go.kr/",
     "ctaLabel": "홈택스에서 반기 심사진행상황 조회하기",
     "ctaHeading": "12월 입금 여부는 반기 심사에서 확인하세요",
     "ctaDescription": "장려금·연말정산·기부금에서 근로장려금 반기 신청 메뉴를 열고 귀속연도와 심사 결과를 확인하세요.",
     "related": [["/blog/earned-income-tax-credit-2026-payment.html",
                  "2026년 8월에 지급한 2025년 귀속 정기분의 계산과 감액 기준을 확인하세요."]],
     "relatedHeading": "함께 읽으면 좋은 글",
     "customHtml": False},

    {
        "file": "장기렌터카_자동차보험_경력인정_2026",
        "slug": "long-term-rental-insurance-history-2026",
        "showThumbnail": True,
        "category": "vehicle",
        "categoryLabel": "자동차",
        "date": "2026-12-02",
        "readMin": 4,
        "ctaHref": "https://taxcalc.co.kr/vehicle/buying.html",
        "ctaLabel": "자동차 구매 총비용 계산하기",
        "ctaHeading": "내 차를 살 때 드는 초기 비용",
        "ctaDescription": "취득세와 공채 등 등록 비용을 계산하고, 자동차보험료는 경력을 반영한 실제 견적을 확인하세요.",
        "related": [["/blog/used-car-income-deduction.html", "중고차 구입가와 보험료·취득세를 구분해 소득공제에 반영하는 기준을 확인하세요."]],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False,
    },

    {
        "file": "육아기_근로시간_단축_급여_계산_신청_2026",
        "slug": "parental-reduced-hours-benefit-2026",
        "showThumbnail": True,
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-12-02",
        "readMin": 4,
        "ctaHref": "https://taxcalc.co.kr/income/salary.html",
        "ctaLabel": "회사 월급 실수령액 계산하기",
        "ctaHeading": "단축 후 회사 월급의 세후 금액은 얼마일까요?",
        "ctaDescription": "회사와 합의한 급여만 입력하고, 고용보험 단축급여는 고용24 모의계산에서 따로 확인하세요.",
        "related": [["/blog/spouse-childbirth-leave-2026.html", "출산을 앞둔 가정이라면 배우자 출산휴가를 출산 전에 쓸 수 있는 시점과 사용 기한도 확인하세요."]],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False,
    },

    {
        "file": "난임시술비_연말정산_30퍼센트_영수증_2026",
        "slug": "fertility-treatment-tax-credit-2026",
        "showThumbnail": True,
        "category": "labor",
        "categoryLabel": "근로 세금",
        "date": "2026-12-03",
        "readMin": 4,
        "ctaHref": "https://taxcalc.co.kr/income/employment.html",
        "ctaLabel": "연말정산 예상 세액 계산하기",
        "ctaHeading": "연말정산의 전체 세액도 가늠해 보세요",
        "ctaDescription": "총급여와 공제를 넣어 전체 예상 세액을 확인하고, 난임시술비의 항목 구분과 30% 적용은 회사 정산 자료에서 확인하세요.",
        "related": [["/blog/medical-expense-tax-credit-3-percent.html", "일반 의료비와 실손보험금까지 있을 때 총급여 3% 기준을 적용하는 순서를 확인하세요."]],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False,
    },

    {
        "file": "상생임대주택_특례_양도기한_계약체결_2026",
        "slug": "cooperative-rental-home-sale-deadline-2026",
        "showThumbnail": True,
        "category": "real-estate",
        "categoryLabel": "부동산",
        "date": "2026-12-03",
        "readMin": 4,
        "ctaHref": "https://taxcalc.co.kr/real-estate/capital-gains.html",
        "ctaLabel": "부동산 양도소득세 계산하기",
        "ctaHeading": "양도차익과 예상 세액을 확인하세요",
        "ctaDescription": "매매가와 취득가로 예상 세액을 계산하고, 상생임대주택 특례의 실제 적용 여부는 계약과 세법상 양도일을 대조해 확인하세요.",
        "related": [["/blog/real-estate-commission.html", "집을 팔 때 세금과 따로 부담하는 중개보수의 상한과 계산 순서를 확인하세요."]],
        "relatedHeading": "함께 읽으면 좋은 글",
        "customHtml": False,
    },
    {'file': '상속주택_취득세_세율_신고기한_2026',
     'slug': 'inherited-home-acquisition-tax-2026',
     'showThumbnail': True,
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-12-03',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html',
     'ctaLabel': '별도로 신고하는 상속세 계산하기',
     'ctaHeading': '상속재산 전체에 대한 세액도 확인하세요',
     'ctaDescription': '이 계산기는 국세인 상속세 예상액을 계산합니다. 주택에 대한 취득세는 그 집의 시가표준액과 적용 세율로 확인하세요.',
     'related': [['/blog/inheritance-tax-guide.html', '상속재산 가액, 공제와 상속세 계산 순서를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '연말정산_추가납부_분납_10만원_2026',
     'slug': 'year-end-tax-installment-2026',
     'showThumbnail': True,
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-03',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#income/employment',
     'ctaLabel': '연말정산 예상 결과 계산하기',
     'ctaHeading': '공제를 반영한 예상 추가납부액을 확인하세요',
     'ctaDescription': '총급여와 공제, 기납부세액을 입력하세요. 분납 기준은 회사가 확정한 원천징수영수증의 소득세 열에서 확인하세요.',
     'related': [['/blog/mid-year-resignation-tax-settlement.html', '연중에 퇴사하거나 이직했다면 근무지별 영수증을 합산하는 순서를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '장애인_자동차세_면제_공동명의_세대분리_2026',
     'slug': 'disabled-vehicle-tax-exemption-2026',
     'showThumbnail': True,
     'category': 'vehicle',
     'categoryLabel': '자동차 세금',
     'date': '2026-12-03',
     'readMin': 4,
     'ctaHref': 'https://taxcalc.co.kr/#vehicle/vehicle-tax',
     'ctaLabel': '감면 전 자동차세 계산하기',
     'ctaHeading': '차량의 표시 배기량으로 일반 세액을 확인하세요',
     'ctaDescription': '배기량과 최초등록연도를 입력하면 감면 전 일반 자동차세를 추정할 수 있습니다. 감면 적용 기간과 실제 고지액은 관할 세무부서에서 확인하세요.',
     'related': [['/blog/december-vehicle-tax-payment-2026.html', '12월분 고지와 납부 조회에서 이미 낸 세금의 기간을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '주택_간주임대료_계산_고가_2주택_2026',
     'slug': 'housing-deemed-rent-deposit-2026',
     'showThumbnail': True,
     'category': 'real-estate',
     'categoryLabel': '부동산 세금',
     'date': '2026-12-03',
     'readMin': 5,
     'ctaHref': 'https://taxcalc.co.kr/#income/comprehensive',
     'ctaLabel': '종합과세 예상세액 계산하기',
     'ctaHeading': '임대소득을 종합과세하는 경우의 세액을 확인하세요',
     'ctaDescription': '간주임대료는 총수입금액에 더합니다. 임대수입에서 필요경비를 차감한 사업소득금액을 구한 뒤 다른 종합소득과의 합산 결과를 확인하세요.',
     'related': [['/blog/cooperative-rental-home-sale-deadline-2026.html',
                  '임대한 주택을 팔 계획이라면 상생임대 특례의 계약 체결일과 양도기한을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '출국납부금_국제질병퇴치기금_환급_1000원_2026',
     'slug': 'departure-fee-refund-2026',
     'category': 'other',
     'categoryLabel': '기타 세금',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://mofa.tour-refund.kr/ko',
     'ctaLabel': '국제질병퇴치기금 환급 확인하기',
     'ctaHeading': '두 날짜를 확인했다면 공식 메뉴를 이용하세요',
     'ctaDescription': '국제질병퇴치기금 메뉴에서 본인인증으로 환급 대상과 신청 이력을 확인할 수 있습니다.',
     'related': [['/blog/duty-free-bag-arrival-tax.html',
                  '출국납부금과 별개로, 면세점 물품을 가지고 귀국할 때 확인할 면세 범위와 자진신고를 다룹니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '투잡_연말정산_이중근로소득_합산_5월신고_2026',
     'slug': 'dual-job-tax-settlement-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-03',
     'readMin': 5,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '근로소득세·연말정산 계산기 열기',
     'ctaHeading': '두 급여를 합친 총급여로 정산액을 추정하세요',
     'ctaDescription': '비과세를 제외한 합산 총급여와 기납부세액을 입력해 예상 정산액을 확인하세요. 실제 신고는 합산 영수증과 공제 증빙을 기준으로 합니다.',
     'related': [['/blog/mid-year-resignation-tax-settlement.html',
                  '같은 해 직장을 옮겼다면 퇴사 때 정산한 세액과 종전 근무지 자료를 확인하는 방법도 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국민연금_지역가입자_보험료_50퍼센트_지원_2026',
     'slug': 'regional-pension-premium-support-2026',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.nps.or.kr/elctcvlcpt/comm/getOHAC0000M5.do?menuId=MN26000006',
     'ctaLabel': '국민연금공단 지원 신청 안내 확인',
     'ctaHeading': '공단에서 신청 자격과 적용 시작월을 확인하세요',
     'ctaDescription': '국민연금 전자민원에서 지역가입자 보험료 지원 서비스를 확인할 수 있습니다. 공단은 신청 내용과 재산·소득 요건을 심사합니다.',
     'related': [['/blog/national-pension-contribution-rate-2027.html',
                  '기준소득월액에 적용하는 2026년과 2027년의 보험료율을 비교해 보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '보수외_소득월액보험료_직장가입자_건강보험료_계산_2026',
     'slug': 'non-payroll-health-insurance-premium-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.nhis.or.kr/nhis/minwon/wbhapa01000m01.do?articleNo=10946867&mode=view',
     'ctaLabel': '건강보험공단 소득 조정·정산 안내',
     'ctaHeading': '소득이 달라졌다면 조정·정산 요건을 확인하세요',
     'ctaDescription': '공단 안내에서 소득 변동 시 신청 대상, 필요한 증빙과 사후 정산 방법을 확인합니다.',
     'related': [['/blog/long-term-care-insurance-rate-2027.html',
                  '급여에서 공제되는 건강보험료와 장기요양보험료의 계산 기준을 확인합니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '임차권등기명령_비용_2026',
     'slug': 'leasehold-registration-order-2026',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://ecfs.scourt.go.kr/psp/index.on',
     'ctaLabel': '법원 전자소송 포털 열기',
     'ctaHeading': '신청할 사건의 납부 금액 확인하기',
     'ctaDescription': '전자소송 포털의 신청 단계에서 인지액, 송달료, 등기신청수수료를 확인할 수 있습니다.',
     'related': [('/blog/jeonse-guarantee-fee-support-2026.html', '전세보증금 반환보증 보증료 지원 2026')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '안심상속_원스톱_신청기한_2026',
     'slug': 'inheritance-asset-lookup-deadline-2026',
     'category': 'inherit',
     'categoryLabel': '상속·증여',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=17400000001&tp_seq=01',
     'ctaLabel': '정부24에서 안심상속 신청 안내 보기',
     'ctaHeading': '조회 대상과 접수 방법 확인하기',
     'ctaDescription': '정부24에서 온라인과 방문 접수 자격을 확인하고 필요한 서류를 준비하세요.',
     'related': [('/blog/inherited-home-acquisition-tax-2026.html', '상속주택 취득세율과 신고기한을 확인하세요.')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '휴업수당_평균임금_70퍼센트_2026',
     'slug': 'shutdown-allowance-average-wage-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://1350.moel.go.kr/home/hp/data/faqView.do?faq_idx=1000000815',
     'ctaLabel': '고용노동부 휴업수당 안내 보기',
     'ctaHeading': '일부만 쉬었다면 근무시간도 확인하세요',
     'ctaDescription': '고용노동부 안내에서 평소 근무시간과 실제 근무시간이 다를 때 휴업수당이 적용되는 경우를 확인할 수 있습니다.',
     'related': [('/blog/minimum-wage-monthly-pay-2027.html', '2027년 최저시급과 주 40시간 기준 월급을 확인하세요.')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '전월세_전환율_법정상한_2026',
     'slug': 'jeonse-monthly-rent-conversion-rate-2026',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://adrhome.reb.or.kr/adrhome/reb/transfer/transferCalculatorForm.do',
     'ctaLabel': '한국부동산원·LH 전월세 전환 계산기',
     'ctaHeading': '변경 전후 보증금으로 월세 확인하기',
     'ctaDescription': '계산기에서 변경 후 임대료를 선택하세요. 보증금만 전환한다면 인상률 적용을 해제하고, 전환 시점의 한국은행 기준금리를 확인해 입력합니다.',
     'related': [('/blog/monthly-rent-tax-credit-8m-refund.html', '월세 세액공제 대상과 환급액 계산 예시')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '정치후원금_세액공제_10만원_2026',
     'slug': 'political-donation-tax-credit-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-03',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.nts.go.kr/nts/cm/cntnts/cntntsView.do?cntntsId=239040',
     'ctaLabel': '국세청 기부금 세액공제 안내 확인하기',
     'ctaHeading': '기부금 유형별 공제 요건 확인하기',
     'ctaDescription': '국세청 안내에서 정치자금기부금의 공제율, 공제 가능한 기부자와 이월 적용 여부를 확인하세요.',
     'related': [('/blog/gohyang-donation-tax-credit.html', '고향사랑기부금 세액공제와 실제 부담액 비교')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '간이대지급금_임금체불_퇴직금_한도_2026',
     'slug': 'simplified-wage-arrears-payment-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/severance.html',
     'ctaLabel': '퇴직금 계산기 열기',
     'ctaHeading': '퇴직급여는 별도로 계산하세요',
     'ctaDescription': '근속기간과 평균임금을 기준으로 추정한 퇴직금입니다. 간이대지급금의 지급 한도는 체불액과 지급 대상 기간을 기준으로 따로 확인하세요.',
     'related': [('/blog/severance-pay-guide.html', '퇴직금 평균임금 산식과 퇴직소득세 차이 확인하기')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '월세_현금영수증_소득공제_신청_2026',
     'slug': 'monthly-rent-cash-receipt-deduction-2026',
     'category': 'labor',
     'categoryLabel': '연말정산',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/rent-credit.html',
     'ctaLabel': '월세 세액공제 계산기 열기',
     'ctaHeading': '월세 세액공제 대상도 확인하세요',
     'ctaDescription': '월세 세액공제의 요건과 추정 공제액을 먼저 확인하세요. 같은 월세에 적용할 공제는 한 가지입니다.',
     'related': [('/blog/credit-card-deduction-25-percent.html', '신용카드 등 소득공제의 25% 계산 기준과 다른 지출 항목 살펴보기')],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '외국인_근로자_단일세율_연말정산_2026',
     'slug': 'foreign-worker-flat-tax-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-04',
     'readMin': 5,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '기본세율로 연말정산 예상액 확인하기',
     'ctaHeading': '기본세율로 정산할 때 예상 세금을 확인하세요',
     'ctaDescription': '비과세를 제외한 총급여와 적용 가능한 공제를 입력해 기본 방식의 세액을 추정하세요. 단일세율과 비거주자 공제 제한은 회사 자료로 따로 확인하세요.',
     'related': [['/blog/dual-job-tax-settlement-2026.html',
                  '한 해 두 곳에서 급여를 받았다면 회사별 원천징수영수증과 근로소득 합산 방법을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국가건강검진_기간_연장_전년도_미수검_2026',
     'slug': 'national-health-checkup-extension-2026',
     'category': 'other',
     'categoryLabel': '생활 정보',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.nhis.or.kr/nhis/healthin/retrieveHealthinCheckUpTargetPerson.do',
     'ctaLabel': '국민건강보험 건강검진 대상조회',
     'ctaHeading': '공단 화면에서 내 검진 대상과 항목을 확인하세요',
     'ctaDescription': '개인 인증 후 일반건강검진 대상 여부를 확인하세요. 전년도 미수검으로 신청했다면 검진기관 예약 전에 대상에 반영됐는지 살펴보세요.',
     'related': [['/blog/health-insurance-out-of-pocket-cap-2026.html',
                  '일반검진과 별도로 납부한 진료비는 본인부담상한제에서 환급 대상이 되는지 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '업무용승용차_비용처리_운행기록부_감가상각비_2026',
     'slug': 'business-passenger-car-expense-2026',
     'category': 'vehicle',
     'categoryLabel': '자동차 세금',
     'date': '2026-12-04',
     'readMin': 5,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/comprehensive.html',
     'ctaLabel': '필요경비 차감 후 종합소득세 예상액 보기',
     'ctaHeading': '필요경비를 반영한 사업소득금액으로 계산하세요',
     'ctaDescription': '인정되는 차량비와 다른 필요경비를 수입에서 뺀 사업소득금액을 입력하세요. 자동차별 경비 인정 요건은 신고 자료에서 따로 확인하세요.',
     'related': [['/blog/long-term-rental-insurance-history-2026.html',
                  '장기렌터카 계약이 끝날 때 보험가입 경력을 확인하려면 별도로 챙길 서류를 보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국민연금_유족연금_중복수령_노령연금_30퍼센트_2026',
     'slug': 'national-pension-survivor-overlap-2026',
     'category': 'labor',
     'categoryLabel': '생활 정보',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/pension-income.html',
     'ctaLabel': '과세대상 노령연금의 연금소득세 계산',
     'ctaHeading': '노령연금의 과세대상 부분은 따로 확인하세요',
     'ctaDescription': '과세대상 노령연금액을 확인한 뒤 연금소득세를 가늠할 수 있습니다. 유족연금은 과세대상 금액에 포함하지 않습니다.',
     'related': [['/blog/parent-dependent-deduction-pension.html',
                  '부모님의 노령연금이 자녀의 연말정산 기본공제에 어떻게 반영되는지 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '신용카드_발행세액공제_부가세_한도_2026',
     'slug': 'card-sales-vat-credit-2026',
     'category': 'business',
     'categoryLabel': '사업 세금',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/vat.html',
     'ctaLabel': '공제 전 기본 부가가치세 계산',
     'ctaHeading': '매출세액과 매입세액의 차이를 확인하세요',
     'ctaDescription': '부가가치세 계산기는 카드 발행세액공제를 자동 반영하지 않습니다. 기본 세액을 확인한 뒤 실제 공제액은 신고서에서 따로 계산하세요.',
     'related': [['/blog/vat-refund-output-input-tax.html',
                  '매입세액이 매출세액보다 큰 경우의 일반과세자 환급 계산을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '해외주식_인적공제_부양가족_양도소득_100만원_2026',
     'slug': 'foreign-stock-dependent-deduction-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '기본공제 대상 인원으로 연말정산 계산',
     'ctaHeading': '기본공제 대상 인원을 확인한 뒤 계산하세요',
     'ctaDescription': '가족의 연간 소득금액과 다른 기본공제 요건을 확인한 뒤 대상 인원으로 예상 세액을 비교하세요. 계산기가 가족의 소득 요건을 판정하지는 않습니다.',
     'related': [['/blog/foreign-stock-loss-netting.html',
                  '증권사 자료를 모을 때 평가손실과 실제 양도손실을 구분하는 방법도 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '한전_에너지캐시백_12월_검침_전기요금_계산_2026',
     'slug': 'kepco-energy-cashback-december-2026',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.pcccr.go.kr/base/board/read?boardManagementNo=7&boardNo=7723&menuLevel=2&menuNo=98',
     'ctaLabel': '한시 지급 단가 공식 안내 보기',
     'ctaHeading': '우리 집 검침분에 적용되는 단가를 확인하세요',
     'ctaDescription': '전력 절감률에 해당하는 1kWh당 단가와 2026년 12월까지의 검침 기준을 공식 안내에서 확인하세요.',
     'related': [['/blog/city-gas-cashback-2026.html',
                  '난방비도 아꼈다면 도시가스 캐시백 신청 조건과 이사한 집의 절감량 계산 방법을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '퇴직연금_세금_연금수령한도_실제수령연차_계산_2026',
     'slug': 'retirement-pension-withdrawal-tax-2026',
     'category': 'finance',
     'categoryLabel': '금융 세금',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/retirement.html',
     'ctaLabel': '일시금 기준 퇴직소득세 계산',
     'ctaHeading': '일시금 기준 세금을 먼저 확인하세요',
     'ctaDescription': '퇴직급여액과 근속연수로 일시금 기준 세금을 추정하세요. IRP 인출세액은 금융회사 이연세액과 실제 수령연차, 남은 연금수령한도를 이용해 확인합니다.',
     'related': [['/blog/severance-irp-payment-exceptions-2026.html',
                  '퇴직금을 받기 전이라면 IRP 이전이 필요한 경우와 일반 계좌 지급 예외를 먼저 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '청년미래적금_2027_기여금_계산_소급_지급',
     'slug': 'youth-future-savings-contribution-2027',
     'category': 'finance',
     'categoryLabel': '금융·투자',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/interest-dividend.html',
     'ctaLabel': '일반 적금의 이자세 계산',
     'ctaHeading': '은행 이자와 정부기여금을 따로 비교하세요',
     'ctaDescription': '예상 이자를 입력해 일반 과세 적금의 원천징수액을 계산할 수 있습니다. 청년미래적금의 기여금은 위 표와 가입 유형으로 따로 확인하세요.',
     'related': [['/blog/youth-leap-account-early-withdrawal-2026.html',
                  '청년도약계좌를 유지 중이라면 중도해지 시점에 따른 비과세와 정부기여금 변화를 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '2027_아동기본수당_금액_현금_상반기_소급',
     'slug': 'child-basic-allowance-2027',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-04',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=17410000001',
     'ctaLabel': '행복출산 기존 급여 통합신청 안내',
     'ctaHeading': '출생신고 뒤 기존 급여 신청 경로를 확인하세요',
     'ctaDescription': '정부24 행복출산에서 아동수당·부모급여·첫만남이용권 등 기존 지원의 통합 신청 절차를 확인할 수 있습니다.',
     'related': [['/blog/newborn-electricity-bill-discount.html',
                  '출생 후 전기요금 감면에 적용되는 신청 요건과 차감액을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '대학원_등록금_연말정산_본인_회사_비과세학자금_2026',
     'slug': 'graduate-school-tuition-tax-credit-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '교육비를 넣어 연말정산 예상 세액 비교',
     'ctaHeading': '공제 대상 교육비로 예상 세액을 비교하세요',
     'ctaDescription': '실제로 부담한 공제 대상 등록금을 교육비 항목에 넣고 예상 세액을 비교하세요. 회사의 비과세 학자금 처리는 급여 담당자에게 확인할 수 있습니다.',
     'related': [['/blog/education-tax-credit-university-900.html',
                  '자녀의 대학 학부 등록금은 900만 원 한도와 장학금 차감 기준을 따로 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '종교단체_기부금_세액공제_한도_교회_헌금_영수증_2026',
     'slug': 'religious-donation-tax-credit-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '공제 대상 기부금으로 예상 세액 계산',
     'ctaHeading': '한도 안에 들어온 기부금을 넣어 보세요',
     'ctaDescription': '계산기 기부금 칸에는 종교단체 한도를 적용한 공제 대상 금액을 넣고 예상 소득세를 비교하세요. 유형별 한도는 이 글의 기준으로 먼저 계산합니다.',
     'related': [['/blog/donation-tax-credit-carryforward-2026.html',
                  '올해 공제받지 못한 기부금을 이월할 수 있는 기간과 잔액 확인 방법을 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '퇴직금_중간정산_세금_최종퇴직_합산_원천징수영수증_2026',
     'slug': 'severance-interim-tax-settlement-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/retirement.html',
     'ctaLabel': '합산 금액과 정산 근속연수로 세액 계산',
     'ctaHeading': '합산 퇴직소득의 산출세액을 확인하세요',
     'ctaDescription': '두 퇴직급여의 합산 금액과 중복을 뺀 정산 근속연수로 산출세액을 추정하세요. 기납부세액 차감과 IRP 과세이연은 최종 원천징수영수증을 확인하세요.',
     'related': [['/blog/severance-interim-payment-jeonse-deposit-2026.html',
                  '전세보증금을 위한 중간정산의 요건과 신청 기간을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '2027_주거급여_1인가구_기준임대료_보증금_월세',
     'slug': 'housing-benefit-rent-calculation-2027',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/',
     'ctaLabel': '복지로에서 국민기초생활보장 모의계산 찾기',
     'ctaHeading': '소득인정액과 가구원 수를 확인하세요',
     'ctaDescription': '복지로의 국민기초생활보장 모의계산에서 적용 연도와 소득·재산을 확인하세요. 임차급여는 주소지 행정복지센터에 신청한 뒤 조사로 결정됩니다.',
     'related': [['/blog/livelihood-benefit-eligibility-2027.html',
                  '자기부담분을 가르는 생계급여 선정기준과 1인 가구 생계급여 계산을 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '돌아가신_부모님_인적공제_사망연도_형제_중복_2026',
     'slug': 'deceased-parent-dependent-deduction-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '부양가족 수에 따른 기본공제 영향 비교',
     'ctaHeading': '기본공제를 적용했을 때 예상 세액을 비교하세요',
     'ctaDescription': '부양가족 수를 바꿔 1명당 기본공제 150만 원의 영향을 추정하세요. 경로우대 추가공제와 최종 신고 내용은 회사의 공제신고서에서 확인하세요.',
     'related': [['/blog/parent-dependent-deduction-pension.html',
                  '부모님이 국민연금을 받았다면 소득금액 100만 원 요건을 판단하는 방법을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '2027_교육급여_소득기준_교육활동지원비',
     'slug': 'education-benefit-income-threshold-2027',
     'category': 'etc',
     'categoryLabel': '생활 경제',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/salary.html',
     'ctaLabel': '예상 월 실수령액 계산',
     'ctaHeading': '가계 예산에 쓸 실수령액을 계산해 보세요',
     'ctaDescription': '연봉 계산기는 세금과 4대보험 공제 후 예상 월급을 보여줍니다. 교육급여의 소득인정액은 실제 가구 소득과 재산을 바탕으로 별도로 산정합니다.',
     'related': [['/blog/housing-benefit-rent-calculation-2027.html',
                  '같은 소득인정액을 쓰는 주거급여의 월 기준과 보증금·월세 환산 방식을 확인할 수 있습니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '고용보험_미적용자_출산급여_150만원_2026',
     'slug': 'maternity-benefit-uninsured-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/freelancer.html',
     'ctaLabel': '프리랜서 대금의 세전·세후 금액 비교',
     'ctaHeading': '용역대금의 세전 금액과 입금액을 비교하세요',
     'ctaDescription': '사업소득으로 원천징수된 금액이 있다면 예상 실수령액을 확인할 수 있습니다. 출산급여 신청에는 거래처와 국세청에서 확인한 소득 자료를 사용하세요.',
     'related': [['/blog/spouse-childbirth-leave-2026.html',
                  '가족 중 근로자가 있다면 배우자 출산휴가 20일의 사용 요건도 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '장병내일준비적금_월55만원_18개월_매칭지원금_2026',
     'slug': 'military-savings-matching-2026',
     'category': 'etc',
     'categoryLabel': '생활 경제',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/interest-dividend.html',
     'ctaLabel': '일반 예금의 이자소득세 비교',
     'ctaHeading': '일반 예금의 세후 이자도 비교해 보세요',
     'ctaDescription': '일반 예금과 적금에서 받은 이자의 예상 세금을 비교할 수 있습니다. 장병내일준비적금의 비과세 적용 여부와 지원금은 가입 은행과 담당 기관에서 확인하세요.',
     'related': [['/blog/youth-future-savings-contribution-2027.html',
                  '청년미래적금의 가입 시기에 따라 정부기여금을 확인하는 방법입니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '기초연금_자동차_차량가액_4000만원_차령10년_2026',
     'slug': 'basic-pension-car-value-2026',
     'category': 'etc',
     'categoryLabel': '생활 경제',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/pension-income.html',
     'ctaLabel': '국민연금의 예상 연금소득세 계산',
     'ctaHeading': '국민연금을 함께 받는다면 세금도 확인하세요',
     'ctaDescription': '계산기는 국민연금 등 연금소득의 예상 세금을 보여줍니다. 기초연금 선정 여부는 소득인정액 조사와 기초연금 규정을 따릅니다.',
     'related': [['/blog/housing-benefit-rent-calculation-2027.html',
                  '주거급여에도 쓰이는 소득인정액과 보증금 월세 환산 방식입니다.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '주거안정장학금_청년월세_통합_2027',
     'slug': 'housing-stability-scholarship-youth-rent-2027',
     'category': 'etc',
     'categoryLabel': '생활 경제',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html',
     'ctaLabel': '월세 계약 중개보수 계산',
     'ctaHeading': '계약에 드는 초기 비용을 계산하세요',
     'ctaDescription': '월세와 보증금을 넣어 중개보수 상한을 알아보고 이사 예산을 세워 보세요.',
     'related': [['/blog/national-scholarship-first-application-2027.html',
                  '등록금 국가장학금은 별도 일정으로 신청합니다. 가구원 동의와 서류 마감도 함께 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '국민연금_반환일시금_반납_분할납부_2026',
     'slug': 'national-pension-lump-sum-repayment-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/pension-income.html',
     'ctaLabel': '국민연금 예상 세금 계산',
     'ctaHeading': '예상 노령연금 확인 후 세금을 계산하세요',
     'ctaDescription': '공단에서 예상 연금액과 그중 과세대상 금액을 확인했다면 공적연금의 예상 세금을 비교해 보세요.',
     'related': [['/blog/national-pension-continued-coverage-2026.html',
                  '아직 일시금을 받기 전이라면 임의계속가입으로 부족한 가입기간을 채울 수 있는지 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '미성년자_청약통장_인정기간_60회_5년_2026',
     'slug': 'minor-housing-subscription-recognition-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '본인 청약 소득공제 세금 비교',
     'ctaHeading': '본인 청약통장 소득공제를 비교하세요',
     'ctaDescription': '성인 근로자가 본인 명의 청약통장으로 소득공제 요건을 충족했다면 해당 연도 적격 납입액을 확인해 예상 세액을 비교해 보세요.',
     'related': [['/blog/housing-subscription-income-deduction.html',
                  '청약통장으로 연말정산을 한다면 근로자 본인의 공제 요건과 무주택확인서 등록 절차를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '전세보증보험_집주인_동의_HUG_다가구_2026',
     'slug': 'hug-jeonse-guarantee-landlord-consent-2026',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-12-05',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html',
     'ctaLabel': '전세 중개보수 계산',
     'ctaHeading': '전세 계약 비용을 계산하세요',
     'ctaDescription': '전세 계약을 비교하고 있다면 보증금과 주택 유형을 넣어 중개보수 상한을 가늠하고 적용 지역의 조례를 확인하세요.',
     'related': [['/blog/jeonse-guarantee-fee-support-2026.html',
                  '보증서 발급과 보증료 납부를 마쳤다면 보증료 지원 조건과 신청 서류를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '주택연금_실거주_예외_요양시설_신탁_2026',
     'slug': 'housing-pension-residence-exception-2026',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/pension-income.html',
     'ctaLabel': '국민연금 예상 소득세 계산',
     'ctaHeading': '국민연금 과세대상 금액도 확인하세요',
     'ctaDescription': '국민연금 등 공적연금을 함께 받고 있다면 과세대상 연금소득을 확인해 예상 세금을 비교할 수 있습니다.',
     'related': [['/blog/basic-pension-car-value-2026.html', '부모님이 기초연금도 살펴보고 있다면 자동차 가액 기준을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '재난적의료비_지원_실손보험금_신청기한_2026',
     'slug': 'catastrophic-medical-expense-support-2026',
     'category': 'other',
     'categoryLabel': '생활 금융',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/employment.html',
     'ctaLabel': '의료비를 반영해 예상 연말정산 계산',
     'ctaHeading': '연말정산을 하는 근로자라면 의료비 부담액을 확인하세요',
     'ctaDescription': '실손보험금이나 지원금으로 보전받은 의료비를 구분하고, 공제 대상 의료비를 넣어 예상 결과를 비교하세요.',
     'related': [['/blog/health-insurance-out-of-pocket-cap-2026.html', '본인부담상한제에서 환급 대상이 되는 병원비의 범위를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '구직촉진수당_알바_소득신고_감액계산_2026',
     'slug': 'job-seeking-allowance-part-time-income-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://taxcalc.co.kr/income/salary.html',
     'ctaLabel': '새 일자리 예상 실수령액 계산',
     'ctaHeading': '일자리의 급여 조건을 비교하고 있다면',
     'ctaDescription': '연봉을 제안받았다면 세전 금액을 넣어 예상 월 실수령액을 비교해 보세요.',
     'related': [['/blog/national-training-card-copay-2026.html', '구직 기간에 직업훈련도 알아본다면 국민내일배움카드 과정 자부담을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '경차_유류세_환급카드_세대_차량_한도_2026',
     'slug': 'light-car-fuel-tax-refund-2026',
     'category': 'vehicle',
     'categoryLabel': '자동차 세금',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/vehicle/vehicle-tax.html',
     'ctaLabel': '자동차세 계산기로 예상 연간 세금 확인',
     'ctaHeading': '경차를 유지할 때 드는 세금도 비교해 보세요',
     'ctaDescription': '배기량과 차령을 넣으면 자동차세를 예상할 수 있습니다. 주유비와 자동차세를 합쳐 차를 바꿀 때 유지비를 비교해 보세요.',
     'related': [['/blog/electric-car-tax-vs-small-car.html', '998cc 경차의 연간 자동차세를 전기차와 비교해 보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '육아휴직_건강보험료_복직정산_분할납부_2026',
     'slug': 'parental-leave-health-insurance-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/income/insurance.html',
     'ctaLabel': '4대보험 계산기로 평소 월 보험료 확인',
     'ctaHeading': '복직 후 평소 내는 보험료도 확인하세요',
     'ctaDescription': '복직 후 보수월액을 넣으면 정산이 없는 달의 예상 4대보험료를 비교할 수 있습니다. 휴직분 정산액은 회사 공제 내역에서 확인하세요.',
     'related': [['/blog/parental-leave-spouse-deduction.html', '복직 전후 월급과 육아휴직급여가 배우자 기본공제에 어떻게 반영되는지 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '해고예고수당_계산_30일_통상임금_3개월_2026',
     'slug': 'dismissal-notice-pay-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/income/salary.html',
     'ctaLabel': '평소 월급과 예상 실수령액 확인',
     'ctaHeading': '평소 받은 월급 구조를 비교하세요',
     'ctaDescription': '정상 지급된 급여의 세전·세후 금액을 비교할 수 있습니다. 해고예고수당은 본문 계산식과 실제 통상임금 내역을 확인하세요.',
     'related': [['/blog/shutdown-allowance-average-wage-2026.html',
                  '계약이 끝나지 않았는데 사용자의 사유로 근무가 줄었다면 휴업수당이 적용되는지 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '보청기_지원금_건강보험_처방_적합관리_2026',
     'slug': 'hearing-aid-health-insurance-benefit-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-06',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/income/employment.html',
     'ctaLabel': '연간 의료비를 반영해 예상 정산액 계산',
     'ctaHeading': '건강보험 급여를 뺀 의료비도 정리하세요',
     'ctaDescription': '올해 실제로 부담한 의료비를 합산해 총급여 대비 공제 가능성을 비교하세요. 공제 대상 여부는 영수증과 요건을 대조합니다.',
     'related': [['/blog/hearing-aid-year-end-tax-credit.html', '보청기 구매 후 부모님 의료비를 연말정산에 넣는 요건과 영수증을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '부모급여_어린이집_차액_월령_보육료_2026',
     'slug': 'parent-benefit-daycare-difference-2026',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/',
     'ctaLabel': '복지로에서 보육료 변경 신청 확인',
     'ctaHeading': '어린이집 입소일과 보육료 적용일을 확인하세요',
     'ctaDescription': '복지로의 복지서비스 신청 메뉴에서 영유아 보육료를 찾고 기존 부모급여의 보육료 자격 변경을 확인할 수 있습니다.',
     'related': [['/blog/child-basic-allowance-2027.html',
                  '2027년 출산을 앞두고 있다면 변경된 아동기본수당과 상반기 출생아 소급 일정을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '육아기_10시_출근제_주30시간_월급_사업주지원_2026',
     'slug': 'late-clock-in-childcare-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-07',
     'readMin': 5,
     'showThumbnail': True,
     'ctaHref': 'https://worklife.kr/website_renew/index/employerSupport/flexible_work_10am_support.asp',
     'ctaLabel': '고용노동부에서 사업주 지원 요건 확인',
     'ctaHeading': '단축 계획을 정한 뒤 회사 지원 요건을 대조하세요',
     'ctaDescription': '사업장의 지원 대상 여부, 출퇴근 기록, 신청 서류는 고용노동부 일생활균형 안내에서 확인할 수 있습니다.',
     'related': [['/blog/parental-reduced-hours-benefit-2026.html',
                  '법정 육아기 근로시간 단축을 검토한다면 단축 급여 계산과 근로자 신청 절차를 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '식대_비과세_월20만원_구내식당_급여명세서_2026',
     'slug': 'tax-exempt-meal-allowance-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-07',
     'readMin': 5,
     'showThumbnail': True,
     'ctaHref': '/income/salary.html',
     'ctaLabel': '식대를 반영해 급여 실수령액 계산',
     'ctaHeading': '급여명세서의 비과세 식대를 확인했다면',
     'ctaDescription': '세전 급여와 실제 비과세 금액을 입력해 월 실수령액을 추정할 수 있습니다.',
     'related': [['/blog/salary-take-home.html', '급여명세서에서 보험료와 원천징수 세금을 나눠 확인하는 방법을 살펴보세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '청년내일저축계좌_미납_납입일_정부지원금_적립중지_2026',
     'slug': 'youth-savings-matching-missed-payment',
     'category': 'finance',
     'categoryLabel': '금융·투자',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://hope.welfareinfo.or.kr/main/main.do',
     'ctaLabel': '자산형성포털에서 내 적립현황 확인',
     'ctaHeading': '입금 날짜를 확인했다면 적립월을 대조하세요',
     'ctaDescription': '포털에 로그인한 뒤 마이 자산관리에서 월별 본인적립금과 정부지원금 내역을 확인할 수 있습니다.',
     'related': [['/blog/youth-leap-account-early-withdrawal-2026.html',
                  '청년도약계좌를 함께 이용한다면 해당 계좌의 중도해지 요건과 기여금 기준을 별도로 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '임금체불_지연이자_연20퍼센트_재직자_퇴직자_2026',
     'slug': 'wage-arrears-delay-interest-2026',
     'category': 'labor',
     'categoryLabel': '근로 세금',
     'date': '2026-12-07',
     'readMin': 5,
     'showThumbnail': True,
     'ctaHref': 'https://labor.moel.go.kr/minwonApply/minwonFormat.do?searchVal=SN001',
     'ctaLabel': '노동포털에서 임금체불 진정 안내 확인',
     'ctaHeading': '임금 원금이 남아 있다면',
     'ctaDescription': '급여일·체불액·지급 내역을 모아 고용노동부 노동포털의 임금체불 진정 절차를 확인할 수 있습니다.',
     'related': [['/blog/simplified-wage-arrears-payment-2026.html',
                  '회사에서 체불임금 원금을 받기 어려운 경우 간이대지급금의 신청 기준과 지급 한도를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '장애인_활동지원_본인부담금_소득별_면제_2026',
     'slug': 'disabled-assistance-copayment-2026',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.mohw.go.kr/menu.es?mid=a10710040700',
     'ctaLabel': '보건복지부 활동지원급여표 확인',
     'ctaHeading': '결정통지서의 지원 구간과 납부액을 확인하세요',
     'ctaDescription': '면제·정액 여부와 활동지원등급을 확인한 뒤 보건복지부의 구간별 표에서 해당 금액을 찾을 수 있습니다.',
     'related': [['/blog/year-end-tax-disability-deduction-2026.html',
                  '가족의 연말정산도 준비 중이라면 별도로 적용하는 장애인 추가공제와 필요한 증명서를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '전입신고_확정일자_우선변제권_신고필증_2026',
     'slug': 'move-in-fixed-date-lease-priority',
     'category': 'real-estate',
     'categoryLabel': '부동산',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/real-estate/commission.html',
     'ctaLabel': '전세·월세 중개보수 계산',
     'ctaHeading': '이사 전 중개보수도 계산해 보세요',
     'ctaDescription': '전세금이나 월세 조건을 입력해 중개보수 상한을 가늠하고 계약서에 적힌 비용과 비교하세요.',
     'related': [['/blog/hug-jeonse-guarantee-landlord-consent-2026.html',
                  '확정일자와 별도로 전세보증금반환보증을 알아본다면 HUG의 통지 방식과 주택 유형별 서류를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '시간제보육_비용_월60시간_당일예약_2026',
     'slug': 'hourly-childcare-fee-reservation-2026',
     'category': 'other',
     'categoryLabel': '생활 경제',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': 'https://www.childcare.go.kr/?menuno=202',
     'ctaLabel': '아이사랑에서 시간제보육 신청 안내 보기',
     'ctaHeading': '아동등록과 이용할 반부터 확인하세요',
     'ctaDescription': '아이사랑의 어린이집 메뉴에서 시간제보육 아동등록과 신청 화면을 차례로 확인할 수 있습니다.',
     'related': [['/blog/parent-benefit-daycare-difference-2026.html',
                  '어린이집 정기 입소도 준비 중이라면 부모급여 현금과 보육료 바우처가 언제 어떻게 달라지는지 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '보험계약대출_이자_해지환급금_2026',
     'slug': 'insurance-policy-loan-interest-2026',
     'category': 'loan',
     'categoryLabel': '대출',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/loan/calculator.html',
     'ctaLabel': '대출 이자와 상환액 계산하기',
     'ctaHeading': '대출 이자와 상환 계획을 비교하세요',
     'ctaDescription': '같은 대출금과 기간에서 금리에 따라 월별 상환액이 어떻게 달라지는지 비교할 수 있습니다.',
     'related': [['/blog/loan-withdrawal.html',
                  '신용대출도 따로 정리할 계획이라면 계약철회와 중도상환의 비용 차이를 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '상속세_장례비_공제_봉안시설_증빙_2026',
     'slug': 'inheritance-funeral-expense-deduction-2026',
     'category': 'inherit',
     'categoryLabel': '상속·증여',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/inherit/inheritance.html',
     'ctaLabel': '장례비 반영한 상속세 계산하기',
     'ctaHeading': '인정되는 장례비를 계산에 반영하세요',
     'ctaDescription': '직접 장례비와 시설비에 각각 한도를 적용한 뒤, 인정되는 채무·공과금과 합산해 입력하세요.',
     'related': [['/blog/inheritance-asset-lookup-deadline-2026.html',
                  '고인의 재산과 채무를 한 번에 조회하려면 안심상속 신청 기한과 조회 가능 항목을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '노란우산_중도해지_세금_해약환급금_2026',
     'slug': 'yellow-umbrella-voluntary-surrender-tax',
     'category': 'business',
     'categoryLabel': '사업 세금',
     'date': '2026-12-07',
     'readMin': 4,
     'showThumbnail': True,
     'ctaHref': '/income/comprehensive.html',
     'ctaLabel': '기타소득 합산 시 세금 비교하기',
     'ctaHeading': '종합과세 대상이면 연간 소득을 합산해 보세요',
     'ctaDescription': '이 도구는 연간 종합소득세를 추정합니다. 해약환급금의 원천징수와 입금액은 위의 방식과 실제 지급명세에서 확인하세요.',
     'related': [['/blog/yellow-umbrella-income-deduction.html',
                  '계약을 계속 유지한다면 납입액의 연간 소득공제 한도와 실제 세금 감소 계산을 확인하세요.']],
     'relatedHeading': '함께 읽으면 좋은 글',
     'customHtml': False},
    {'file': '개인실손_중지_단체실손_퇴직재개_2026', 'slug': 'personal-group-indemnity-suspension-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': '/income/insurance.html', 'ctaLabel': '급여의 4대보험 공제액 계산하기', 'ctaHeading': '급여에서 공제되는 보험료를 확인하세요', 'ctaDescription': '급여에서 빠지는 4대보험 공제액을 계산하는 도구입니다. 민간 실손보험료는 보험사에서 확인하세요.', 'related': [['/blog/medical-expense-tax-credit-3-percent.html', '실손보험금을 받은 의료비가 연말정산에 어떻게 반영되는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '착오송금_반환지원_신청기한_2026', 'slug': 'mistaken-transfer-recovery-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://fins.kdic.or.kr/', 'ctaLabel': '착오송금 반환지원 대상 확인', 'ctaHeading': '예금보험공사에서 내 거래의 지원 대상을 확인하세요', 'ctaDescription': '금융안심포털에서 반환지원 신청 가능 여부와 구비 서류를 확인할 수 있습니다.', 'related': [['/blog/deposit-insurance-limit-interest-2026.html', '은행 예금이 보호되는 한도와 원금·이자 합산 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전월세_신고제_과태료_신고기한_2026', 'slug': 'late-lease-report-penalty-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://rtms.molit.go.kr/main/serviceInfo.do', 'ctaLabel': '주택 임대차 신고 안내 확인', 'ctaHeading': '내 계약의 신고 대상과 접수 방법을 확인하세요', 'ctaDescription': '부동산거래관리시스템에서 신고 지역, 임대료 기준과 방문·온라인 신고 방법을 확인할 수 있습니다.', 'related': [['/blog/move-in-fixed-date-lease-priority.html', '임대차 신고를 처리한 뒤 전입신고·확정일자와 보증금 보호 시점을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동차세_폐차_환급_말소등록_2026', 'slug': 'vehicle-tax-scrap-refund-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.car365.go.kr/ccpt/carlife/scrcar/ersrPrcsProcssView.do', 'ctaLabel': '폐차와 말소등록 절차 확인', 'ctaHeading': '폐차장에서 받은 안내와 말소 절차를 대조하세요', 'ctaDescription': '자동차365에서 말소등록 확인 방법과 정기 고지서가 이미 나온 경우의 절차를 확인하세요.', 'related': [['/blog/vehicle-tax-sale-refund.html', '차를 판매한 경우에는 소유권 이전등록일로 연납 자동차세를 정산하는 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연차사용촉진_절차_미사용_연차수당_2026', 'slug': 'unused-annual-leave-promotion-pay-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://labor.moel.go.kr/minwonApply/minwonFormat.do?searchVal=SN001', 'ctaLabel': '고용노동부 노동포털에서 진정 안내 확인', 'ctaHeading': '미사용 연차의 수당 지급 근거를 확인하세요', 'ctaDescription': '연차대장과 서면 촉구·지정 기록을 대조한 뒤 임금 진정 안내를 확인할 수 있습니다.', 'related': [['/blog/wage-arrears-delay-interest-2026.html', '받아야 할 임금이 지급일을 넘겼다면 재직자와 퇴직자의 지연이자 적용 시점을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동차_검사_과태료_지연일_검사기간_2026', 'slug': 'vehicle-inspection-late-fee-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.cyberts.kr/portal/main.do', 'ctaLabel': '사이버검사소에서 검사기간 확인', 'ctaHeading': '내 차의 검사기간 마지막 날을 확인하세요', 'ctaDescription': '한국교통안전공단 사이버검사소에서 차량별 검사기간과 예약 가능한 일정을 확인할 수 있습니다.', 'related': [['/blog/vehicle-tax-scrap-refund-2026.html', '수리 중인 차량을 폐차하기로 했다면 검사 일정과 별도로 말소등록일에 따른 자동차세 정산을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '신생아_특례대출_1주택_디딤돌_대환_2026', 'slug': 'birth-special-mortgage-refinance-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/loan/calculator.html', 'ctaLabel': '대출금 상환표 비교하기', 'ctaHeading': '대환 전후 상환액을 같은 기간으로 비교하세요', 'ctaDescription': '은행에서 안내받은 원금과 금리, 남은 상환기간을 넣어 비교하세요. 상환수수료와 초기 비용은 별도로 확인해야 합니다.', 'related': [['/blog/mortgage-interest-income-deduction.html', '대환 과정에서 차주를 바꾸거나 연말정산에서 주담대 이자를 공제받고 있다면 소득공제 조건과 증빙을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '주택임대_사업장현황신고_2월10일_5월신고_2027', 'slug': 'housing-rental-business-status-report-2027', 'category': 'real-estate', 'categoryLabel': '부동산 세금', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/comprehensive.html', 'ctaLabel': '종합과세 예상 세액 계산', 'ctaHeading': '종합과세로 신고할 금액을 비교하세요', 'ctaDescription': '임대수입에서 인정되는 필요경비를 반영한 뒤 다른 종합소득과 합산할 경우의 예상 세액을 확인하세요.', 'related': [['/blog/housing-deemed-rent-deposit-2026.html', '보증금이 큰 임대주택을 보유했다면 간주임대료를 수입에 더하는 조건과 2026년 고가 2주택 계산 사례를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '가족요양_급여_60분_90분_월160시간_2026', 'slug': 'family-caregiver-home-care-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.nhis.or.kr/static/html/wbda/c/wbdac04.html', 'ctaLabel': '공단의 장기요양급여 이용 안내', 'ctaHeading': '국민건강보험공단에서 이용 절차를 확인하세요', 'ctaDescription': '장기요양인정서를 받은 뒤 방문요양을 이용할 기관의 계약과 급여 제공 절차를 확인할 수 있습니다.', 'related': [['/blog/long-term-care-insurance-rate-2027.html', '서비스 이용 때 내는 본인부담금과 별도로, 매달 급여에서 공제되는 장기요양보험료 계산 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '조기노령연금_감액_재취업_2026', 'slug': 'pension-early-claim-reduction-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.nps.or.kr/pnsinfo/ntpsklg/getOHAF0056M0.do?menuId=MN24001118', 'ctaLabel': '국민연금공단 노령연금 안내', 'ctaHeading': '청구할 달의 예상연금액을 확인하세요', 'ctaDescription': '공단에서 조기노령연금 신청 요건, 청구 방법과 구비서류를 확인하세요.', 'related': [['/blog/national-pension-continued-coverage-2026.html', '가입기간이 10년에 미치지 않는다면 60세 이후 부족한 기간을 채울 수 있는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '보금자리론_중도상환수수료_부분상환_2026', 'slug': 'mortgage-fixed-rate-prepayment-fee-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/loan/calculator.html', 'ctaLabel': '대출원리금 상환액 비교하기', 'ctaHeading': '부분 상환 후 대출원리금을 비교하세요', 'ctaDescription': '남은 원금과 같은 금리, 기간을 입력해 상환표를 비교하세요. 약정 수수료는 별도로 확인하세요.', 'related': [['/blog/birth-special-mortgage-refinance-2026.html', '일부 상환과 함께 대환을 검토한다면 기존 대출 상환 비용과 신생아 특례대출의 신청 조건을 비교하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '암_산정특례_재등록_5년_종료일_2026', 'slug': 'health-special-calculation-renewal-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-08', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.nhis.or.kr/renewal_popup/poster/20260608_poster_longdesc_1.html', 'ctaLabel': '건강보험공단 산정특례 안내', 'ctaHeading': '종료일과 재등록 신청 절차를 확인하세요', 'ctaDescription': '공단이 안내하는 등록내역 조회 경로와 신청서 제출 방법을 확인할 수 있습니다.', 'related': [['/blog/catastrophic-medical-expense-support-2026.html', '산정특례를 적용한 뒤에도 의료비 부담이 크다면 재난적의료비 지원의 소득 기준과 신청기한을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_일괄제공_동의_이직_신청기간_2026', 'slug': 'year-end-tax-bulk-data-consent-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.hometax.go.kr/', 'ctaLabel': '국세청 홈택스 열기', 'ctaHeading': '홈택스에서 회사와 동의 상태를 확인하세요', 'ctaDescription': '연말정산 일괄제공의 근로자용 메뉴에서 현재 회사와 기존 동의 상태를 확인할 수 있습니다.', 'related': [['/blog/year-end-tax-dependent-data-consent-2026.html', '자녀나 부모님의 간소화자료도 확인해야 한다면 부양가족 자료제공 동의의 신청 순서와 소득 요건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '청년_주택드림_청약통장_이자_비과세_2026', 'slug': 'youth-housing-dream-interest-tax-exemption-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://nhuf.molit.go.kr/FP/FP07/FP0701/FP07010302.jsp', 'ctaLabel': '주택도시기금 청약통장 자주 묻는 질문', 'ctaHeading': '전환과 비과세 신청에 필요한 서류를 확인하세요', 'ctaDescription': '기존 청약통장이 있거나 세대주의 배우자로 가입했다면 주택도시기금 안내에서 해당하는 조건을 확인하세요.', 'related': [['/blog/housing-subscription-income-deduction.html', '청약통장 납입액으로 연말정산에서 공제를 받을 수 있는지와 배우자 적용 조건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': 'K패스_모두의카드_환급_계산_2026', 'slug': 'k-pass-all-card-refund-comparison-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://korea-pass.kr/', 'ctaLabel': '모두의카드 누리집 열기', 'ctaHeading': '내 등록 주소와 월 환급액을 확인하세요', 'ctaDescription': '앱이나 누리집에서 등록 카드와 이용자 유형, 해당 월의 인정 교통비 및 환급액을 확인하세요.', 'related': [['/blog/light-car-fuel-tax-refund-2026.html', '출퇴근에 자가용도 이용한다면 경차 유류세를 돌려받는 차량 조건과 한도를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '간이과세자_부가세_납부면제_4800만원_환산_2026', 'slug': 'simplified-vat-payment-exemption-threshold-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/vat.html', 'ctaLabel': '부가가치세 계산기 열기', 'ctaHeading': '12개월 계속 영업한 사업장의 예상 부가세를 계산하세요', 'ctaDescription': '납부 면제 기준을 확인한 뒤 연간 공급대가와 적격 매입액을 넣어 보세요. 개업·휴업·폐업 기간의 환산은 글의 예시를 이용하세요.', 'related': [['/blog/business-closure-vat-deadline-2026.html', '폐업했다면 다음 달 25일 신고기한과 남아 있는 상품·장비를 확인하는 순서를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '산재_휴업급여_평균임금_지급기간_2026', 'slug': 'industrial-accident-temporary-disability-wage-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/severance.html', 'ctaLabel': '퇴직금 계산기에서 평균임금 살펴보기', 'ctaHeading': '임금 자료에서 하루 평균임금의 계산 구조를 확인하세요', 'ctaDescription': '퇴직금 계산기의 평균임금 계산은 구조를 이해하는 용도입니다. 산재 급여는 공단이 인정한 기준과 일수를 적용합니다.', 'related': [['/blog/shutdown-allowance-average-wage-2026.html', '회사의 사정으로 쉬었다면 휴업수당의 적용 기준과 평균임금 계산 예시를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '실업급여_구직활동_인정_온라인특강_증빙_2026', 'slug': 'unemployment-recognition-job-activity-evidence-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.work24.go.kr/cm/c/d/0180/retrieveSiteEasyDetailHpcm.do?tycd=E6T00&utzeGuidId=GUID000104', 'ctaLabel': '고용24 실업인정 인터넷 신청 안내 보기', 'ctaHeading': '이번 실업인정에 필요한 활동과 제출 절차를 확인하세요', 'ctaDescription': '고용24 안내에서 내 차수의 의무 횟수, 증빙 첨부 위치, 최종 제출 여부를 확인하는 순서를 볼 수 있습니다.', 'related': [['/blog/early-reemployment-allowance-2026.html', '실업급여를 받다가 취업했다면 재취업 전날 남은 일수를 기준으로 조기재취업수당 조건을 확인하세요.'], ['/blog/unemployment-pension-credit-2026.html', '실업 기간에 국민연금 가입기간을 이어가려면 실업크레딧 신청 시기와 보험료를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '사업용_신용카드_등록전_부가세_매입공제_2026', 'slug': 'vat-business-card-registration-before-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/vat.html', 'ctaLabel': '부가가치세 계산기 열기', 'ctaHeading': '적격 카드 매입의 세액을 합산해 예상 부가세를 계산하세요', 'ctaDescription': '적격으로 확인한 매입과 매출을 입력하세요. 계산기는 거래별 공제 요건을 판정하지 않으므로 신고 전에는 전표와 홈택스 내역을 대조하세요.', 'related': [['/blog/vat-refund-output-input-tax.html', '카드 전표의 공제액을 정리했다면 전체 매출세액과 매입세액으로 납부액이나 환급액을 계산해 보세요.'], ['/blog/card-sales-vat-credit-2026.html', '사업자가 손님에게 카드 전표를 발급한 경우에 적용할 수 있는 별도의 세액공제 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '묵시적_갱신_해지_통보_보증금_2026', 'slug': 'rent-tacit-renewal-tenant-notice-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html', 'ctaLabel': '부동산 중개보수 계산기 열기', 'ctaHeading': '새집 계약을 준비한다면 중개보수 상한도 확인하세요', 'ctaDescription': '새로 계약할 지역과 거래금액을 넣어 중개보수 상한을 살펴보세요. 계약 종료일과 보증금 반환일은 통지와 합의 기록을 기준으로 확인합니다.', 'related': [['/blog/leasehold-registration-order-2026.html', '계약 종료 뒤 보증금이 남았다면 임차권등기명령을 신청할 때 드는 등록면허세와 송달료를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '카드포인트_계좌입금_입금시간_2026', 'slug': 'credit-point-refund-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-09', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://www.cardpoint.or.kr/', 'ctaLabel': '여신금융협회 통합조회 열기', 'ctaHeading': '카드사별 계좌입금 가능 포인트를 확인하세요', 'ctaDescription': '공식 서비스에서 본인 확인을 한 뒤 카드사별 입금 가능액과 처리 안내를 확인할 수 있습니다.', 'related': [['/blog/telecom-unclaimed-refund-2026.html', '번호이동이나 해지 뒤 돌려받지 못한 통신요금이 있는지 조회하는 순서를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '사업소득_간이지급명세서_11월지급분_12월31일_2026', 'slug': 'simplified-business-income-statement-monthly-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-10', 'readMin': 4, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/freelancer.html', 'ctaLabel': '프리랜서 3.3% 계산기 열기', 'ctaHeading': '세전 지급액과 실제 이체액을 대조해 보세요', 'ctaDescription': '3.3% 원천징수 대상인 경우 세전 용역비로 세금과 예상 실입금액을 확인할 수 있습니다.', 'related': [['/blog/other-income-tax-8-8-guide.html', '한 차례의 강연이나 원고 작성처럼 일시적 용역이라면 기타소득에 해당할 때의 원천징수 기준도 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '생계비계좌_월250만원_입금한도_2026', 'slug': 'protected-living-expense-account-monthly-cap-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.korea.kr/news/policyNewsView.do?newsId=148973152&pWise=sub&pWiseSub=C3', 'ctaLabel': '2027년 관리계좌 공식 안내 보기', 'ctaHeading': '초과 입금 처리 변경일을 확인하세요', 'ctaDescription': '2027년 1월 1일부터 적용하는 관리계좌 조건과 초과 입금액 반환 예외를 확인할 수 있습니다.', 'related': [['/blog/wage-arrears-delay-interest-2026.html', '은행의 송금 반환과 별개로 급여 지급 자체가 늦어졌다면 임금체불 지연이자 적용 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_장애연금_초진일_보험료_2026', 'slug': 'national-pension-disability-first-treatment-2026', 'category': 'labor', 'categoryLabel': '생활 금융', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.nps.or.kr/pnsinfo/ntpsklg/getOHAF0065M0.do', 'ctaLabel': '국민연금공단 장애연금 안내 보기', 'ctaHeading': '초진일과 필요한 심사 자료를 확인하세요', 'ctaDescription': '국민연금공단에서 청구 방법과 장애 유형별 서류를 확인할 수 있습니다.', 'related': [['/blog/national-pension-continued-coverage-2026.html', '노령연금 준비 중이라면 60세 이후 임의계속가입의 조건과 가입기간을 채우는 방법을 따로 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '신속채무조정_연체전_30일_신청자격_2026', 'slug': 'rapid-debt-adjustment-before-delinquency-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://cyber.ccrs.or.kr/debt/apply/guide.do', 'ctaLabel': '신용회복위원회 상담 안내 보기', 'ctaHeading': '결제일 전에 채무 목록을 정리해 보세요', 'ctaDescription': '소득과 금융회사별 잔액을 정리한 뒤, 신용회복위원회에서 방문·온라인 상담 방법과 필요한 자료를 확인할 수 있습니다.', 'related': [['/blog/protected-living-expense-account-monthly-cap-2026.html', '생활비 계좌가 필요한 상황이라면 생계비계좌에 얼마까지 입금할 수 있는지 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '1년미만연차_월별발생_11일_15일_2026', 'slug': 'annual-leave-monthly-accrual-under-one-year-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://1350.moel.go.kr/rtmview.do?id=1000242374', 'ctaLabel': '고용노동부 1350 연차 발생일 안내 보기', 'ctaHeading': '입사일과 월별 연차 발생일을 대조해 보세요', 'ctaDescription': '고용노동부 안내에서 1개월 개근 뒤 발생일과 최초 1년 동안의 사용기간을 확인할 수 있습니다.', 'related': [['/blog/unused-annual-leave-promotion-pay-2026.html', '회사가 휴가를 쓰라는 통지를 보냈다면, 서면 사용촉진 절차와 미사용 수당에 영향을 주는 조건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민취업지원제도_취업성공수당_6개월_12개월_2026', 'slug': 'employment-success-incentive-six-twelve-months-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://m.work24.go.kr/ua/z/z/1300/selectEmssRqutIntro.do?intro=1', 'ctaLabel': '고용24 취업성공수당 신청 안내 보기', 'ctaHeading': '내가 신청할 근속 회차를 확인하세요', 'ctaDescription': '고용24에서 첫 취업 인정 기간과 근속 기준, 지급신청서와 첨부 서류를 확인할 수 있습니다.', 'related': [['/blog/job-seeking-allowance-part-time-income-2026.html', '구직 중에 받은 아르바이트 소득을 신고해야 한다면 구직촉진수당의 소득 신고 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '휴면예금_찾아줌_조회_온라인_지급신청_2026', 'slug': 'dormant-deposit-online-payment-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.kinfa.or.kr/cyber/pymntReqst/indvdlinfo.do', 'ctaLabel': '서민금융진흥원 휴면예금 조회 열기', 'ctaHeading': '본인 명의로 출연된 예금과 보험금을 확인하세요', 'ctaDescription': '서민금융진흥원 디지털센터에서 조회한 금액, 출연 금융회사, 온라인 지급 신청 가능 여부를 확인할 수 있습니다.', 'related': [['/blog/credit-point-refund-2026.html', '이용하지 않은 카드포인트도 있다면 통합조회에서 본인 계좌로 입금할 수 있는 항목을 확인하세요.'], ['/blog/telecom-unclaimed-refund-2026.html', '번호이동이나 해지 뒤 남은 통신요금을 확인하는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': 'HUG_전세보증보험_이행청구_기간_임차권등기_2026', 'slug': 'hug-jeonse-guarantee-performance-claim-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.khug.or.kr/hug/web/ge/er/geer000900.jsp', 'ctaLabel': 'HUG 보증이행 청구요건 확인하기', 'ctaHeading': '내 보증사고 유형과 청구 요건을 확인하세요', 'ctaDescription': '보증서와 종료 통지 기록을 준비한 뒤 HUG의 자가진단에서 내 보증사고의 요건을 확인할 수 있습니다.', 'related': [['/blog/leasehold-registration-order-2026.html', '등기명령을 신청할 때 필요한 등록면허세와 송달료를 확인하세요.'], ['/blog/rent-tacit-renewal-tenant-notice-2026.html', '묵시적으로 계약이 연장됐다면 통지 도달 이후의 종료일 계산을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '소상공인_고용보험료_지원_접수마감_등급별환급_2026', 'slug': 'small-business-owner-employment-insurance-premium-support-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.sbiz24.kr/#/pbanc/559', 'ctaLabel': '소상공인24 공식 접수 상태 보기', 'ctaHeading': '2026년 접수기간과 지원 조건을 확인하세요', 'ctaDescription': '소상공인24 공고에서 현재 접수 표시와 2026년 지원 조건을 확인할 수 있습니다. 이미 신청했다면 신청 당시 이용한 서비스의 신청 내역을 확인하세요.', 'related': [['/blog/self-employed-unemployment-benefit-closure-2026.html', '폐업을 고려하고 있다면 자영업자 고용보험에서 실업급여를 받을 수 있는 조건과 준비 자료를 확인하세요.'], ['/blog/durunuri-insurance-support-2026.html', '직원을 채용했다면 두루누리 사회보험료 지원 대상과 계산 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '육아퇴사_실업급여_자진퇴사_휴직거절_2026', 'slug': 'unemployment-benefit-resignation-childcare-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://m.work24.go.kr/cm/c/f/1100/selecSystInfo.do?systId=SI00000387', 'ctaLabel': '고용24 구직급여 신청 안내 보기', 'ctaHeading': '내 구직급여 신청 순서를 확인하세요', 'ctaDescription': '고용24에서 이직확인서 확인, 구직신청과 수급자격 신청 순서를 확인할 수 있습니다.', 'related': [['/blog/parental-reduced-hours-benefit-2026.html', '근무시간을 줄여 계속 일할 수 있다면 육아기 근로시간 단축과 급여 계산을 살펴보세요.'], ['/blog/unemployment-recognition-job-activity-evidence-2026.html', '구직급여 수급자격을 인정받은 뒤에는 재취업활동 증빙과 제출 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직연금_위험자산_70퍼센트_IRP_DC_매수한도_2026', 'slug': 'retirement-pension-risk-assets-limit-2026', 'category': 'finance', 'categoryLabel': '금융·투자', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-saving', 'ctaLabel': '연금저축·IRP 세액공제 계산하기', 'ctaHeading': '올해 IRP에 납입한 금액의 세액공제도 확인하세요', 'ctaDescription': '세액공제 계산기에는 평가잔액 대신 올해 공제 대상 납입액을 입력하세요. ETF 매수 여유는 위의 평가액 계산과 금융회사의 주문 화면에서 확인합니다.', 'related': [['/blog/severance-irp-payment-exceptions-2026.html', '퇴직 전이라면 퇴직급여가 IRP로 들어오는 기준과 일반 통장으로 받을 수 있는 예외를 확인하세요.'], ['/blog/retirement-pension-withdrawal-tax-2026.html', 'IRP에서 돈을 꺼낼 때는 별도로 연금수령한도와 인출에 따른 세금을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '카드할부항변권_헬스장폐업_잔여할부금_2026', 'slug': 'credit-card-installment-payment-dispute-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.kca.go.kr/odr/pg/ma/cnsutInfo1.do', 'ctaLabel': '1372 소비자상담 신청 안내', 'ctaHeading': '항변 접수나 환급에 다툼이 있다면 상담하세요', 'ctaDescription': '카드 명세서와 계약서, 서비스 중단 자료, 카드사 답변을 준비한 뒤 소비자상담에서 다음 절차를 확인하세요.', 'related': [['/blog/gym-pt-culture-tax-deduction.html', '헬스장 결제 내역을 정리할 때 시설 이용료와 PT 비용이 영수증에서 어떻게 구분되는지도 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건강생활실천지원금제_예방형_관리형_대상_신청_2026', 'slug': 'health-practice-incentive-preventive-management-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.nhis.or.kr/nhis/healthin/retrieveHealthInIncvPartAply.do', 'ctaLabel': '공단에서 대상자 조회·참여 신청', 'ctaHeading': '공단 화면에서 내 참여 유형을 확인하세요', 'ctaDescription': '본인 인증 후 대상자 조회 화면에서 예방형 또는 관리형과 신청 가능 여부를 확인하세요.', 'related': [['/blog/national-health-checkup-extension-2026.html', '일반건강검진을 아직 받지 못했다면 검진 대상 기간과 전년도 미수검 신청 방법을 확인하세요.'], ['/blog/health-insurance-out-of-pocket-cap-2026.html', '이미 낸 진료비가 크다면 건강보험 본인부담상한제에 포함되는 병원비와 환급 확인 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상가임대차_계약갱신요구권_10년_통지기한_2026', 'slug': 'commercial-lease-renewal-ten-years-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-10', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://adrhome.reb.or.kr/adrhome/reb/LO010100/03/10301000000002022101316', 'ctaLabel': '임대차분쟁조정 신청 안내 보기', 'ctaHeading': '거절 사유에 다툼이 있다면 계약과 통지 자료를 모으세요', 'ctaDescription': '공식 안내에서 상가건물 임대차 대상과 분쟁조정 신청 절차를 확인하세요.', 'related': [['/blog/rent-tacit-renewal-tenant-notice-2026.html', '주택의 묵시적 갱신 후 해지를 알아보는 중이라면, 주택 계약에서 통지 도달일을 기준으로 기간을 계산하는 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '푸른씨앗_퇴직연금_100인미만_지원금_2027', 'slug': 'blue-seed-retirement-fund-company-size-2027', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://eiec.kdi.re.kr/policy/materialView.do?num=278465', 'ctaLabel': '고용노동부 푸른씨앗 가입 확대 안내', 'ctaHeading': '우리 회사의 인원 기준과 적용일을 확인하세요', 'ctaDescription': '고용노동부 안내에서 2026년 하반기와 2027년의 사업장 규모 기준을 비교하세요.', 'related': [['/blog/severance-irp-payment-exceptions-2026.html', '퇴직 시점에 어느 계좌로 지급되는지 궁금하다면 일반 퇴직금의 IRP 이전 요건과 예외부터 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '일상생활배상책임보험_누수_아랫집_손해방지비용_2026', 'slug': 'personal-liability-insurance-water-leak-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://eiec.kdi.re.kr/policy/materialView.do?num=255515', 'ctaLabel': '금융감독원 누수 분쟁 사례 보기', 'ctaHeading': '보험사에 접수하기 전에 비용 항목을 나눠 보세요', 'ctaDescription': '금융감독원 사례에서 아랫집 피해 배상과 손해방지비용의 판단 기준을 확인할 수 있습니다.', 'related': [['/blog/long-term-repair-reserve-refund.html', '이사 정산도 앞두고 있다면 세입자가 낸 장기수선충당금의 반환과 납부확인서 발급 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '비과세종합저축_가입대상_한도_만기_2026', 'slug': 'tax-free-comprehensive-savings-eligibility-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/interest-dividend', 'ctaLabel': '일반 예금 이자세 계산하기', 'ctaHeading': '예금의 세후 이자를 비교하세요', 'ctaDescription': '예상 세전 이자를 넣어 일반 예금의 원천징수액을 계산하고 비과세를 적용했을 때와 비교할 수 있습니다.', 'related': [['/blog/deposit-insurance-limit-interest-2026.html', '비과세 한도와 별개로 예금 원금과 이자가 얼마나 보호되는지 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건강보험료_체납_분할납부_3회_2026', 'slug': 'nhis-overdue-premium-installment-plan-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/flDownload.do?flSeq=169566643', 'ctaLabel': '건강보험 체납보험료 분할납부 신청서 보기', 'ctaHeading': '체납 월과 금액을 확인한 뒤 신청하세요', 'ctaDescription': '공단에서 월별 보험료와 연체금을 확인하고 신청서에 필요한 정보와 제출 경로를 문의하세요.', 'related': [['/blog/november-health-insurance-after-closure.html', '폐업했는데 새로 나온 지역보험료가 소득 감소를 반영하지 않았다면 조정·정산 신청 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '청년_버팀목_전세대출_연장_나이_소득_2026', 'slug': 'youth-butimok-jeonse-loan-renewal-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/loan/calculator.html', 'ctaLabel': '대출이자 계산하기', 'ctaHeading': '연장 후 대출잔액과 금리를 확인하세요', 'ctaDescription': '은행에서 받은 금리와 잔액, 약정의 상환 방식을 넣어 월 납부액을 비교해 보세요.', 'related': [['/blog/rent-tacit-renewal-tenant-notice-2026.html', '이미 묵시적으로 갱신된 집에서 이사를 계획한다면 해지 통지 도달일과 계약 종료일을 따로 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '부가세_대손세액공제_요건_확정시기_계산_2026', 'slug': 'vat-bad-debt-tax-credit-confirmed-date-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/vat.html', 'ctaLabel': '부가가치세 계산기 열기', 'ctaHeading': '대손 공제를 반영할 과세기간의 전체 부가세를 확인하세요', 'ctaDescription': '부가세 계산기는 일반 매출과 매입의 예상세액을 비교하는 도구입니다. 대손자료로 계산한 별도 조정액은 실제 확정신고서와 대조하세요.', 'related': [['/blog/vat-refund-output-input-tax.html', '대손세액을 반영한 뒤 매출세액과 매입세액으로 전체 납부액이나 환급액을 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '산모신생아_건강관리_지원_바우처_2026', 'slug': 'postnatal-home-care-voucher-deadline-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/', 'ctaLabel': '복지로에서 산모·신생아 건강관리 신청 확인', 'ctaHeading': '방문 일정이 정해지면 이용 완료일까지 확인하세요', 'ctaDescription': '복지로에서 산모·신생아 건강관리 서비스를 검색해 신청할 수 있습니다. 신생아 입원 예외가 필요하다면 주소지 보건소에서 날짜와 제출 서류부터 확인하세요.', 'related': [['/blog/postpartum-care-tax-credit-2026.html', '조리원에 직접 낸 비용은 연말정산에서 어느 범위까지 의료비로 인정되는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '희망리턴패키지_점포철거비_접수마감_정산서류_2026', 'slug': 'hope-return-store-demolition-fee-eligibility-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/vat', 'ctaLabel': '부가세 계산기 열기', 'ctaHeading': '폐업할 때 부가세 예상액도 확인하세요', 'ctaDescription': '부가세 계산기는 과세 매출과 공제 가능한 매입을 바탕으로 예상세액을 계산합니다. 점포철거비 지원 한도는 사업 공고의 면적과 실제 지출 기준으로 확인합니다.', 'related': [['/blog/self-employed-unemployment-benefit-closure-2026.html', '폐업 뒤 자영업자 고용보험 가입기간과 구직급여 수급 요건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '실업급여_상병급여_입원_청구기한_2026', 'slug': 'unemployment-sickness-benefit-claim-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.work24.go.kr/cm/main.do', 'ctaLabel': '고용24에서 상병급여 청구 메뉴 확인', 'ctaHeading': '고용센터 안내를 받은 뒤 청구 내역을 확인하세요', 'ctaDescription': '고용24에서 실업급여, 실업인정, 상병급여 청구 순서로 들어가세요. 본인의 제출 증빙과 다음 실업인정일은 담당 고용센터에서 확인합니다.', 'related': [['/blog/unemployment-recognition-job-activity-evidence-2026.html', '구직이 가능해진 뒤 일반 실업인정에 제출할 재취업활동 증빙을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '개인워크아웃_연체90일_신규채무30퍼센트_2026', 'slug': 'individual-workout-overdue-ninety-days-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://cyber.ccrs.or.kr/debt/apply/guide.do', 'ctaLabel': '신용회복위원회 상담 안내 확인', 'ctaHeading': '금융회사별 채무 내역으로 상담을 준비하세요', 'ctaDescription': '채무별 연체 시작일과 원금, 최근 6개월 내 대출 실행 내역을 정리하면 현재 신청할 수 있는 채무조정을 확인하기 쉽습니다.', 'related': [['/blog/rapid-debt-adjustment-before-delinquency-2026.html', '연체 30일 이하라면 신속채무조정의 신청 요건과 상담 준비 자료를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '2027_한부모가족_아동양육비_중위소득66퍼센트', 'slug': 'single-parent-child-support-income-threshold-2027', 'category': 'other', 'categoryLabel': '지원금', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/', 'ctaLabel': '복지로에서 한부모가족 지원 찾기', 'ctaHeading': '우리 가구에 적용할 신청 절차를 확인하세요', 'ctaDescription': '복지로에서 한부모가족 지원을 찾고 가구원 수와 소득·재산 확인 자료를 준비하세요. 신청에 적용되는 기준과 보완 서류는 주민센터에도 문의할 수 있습니다.', 'related': [['/blog/child-basic-allowance-2027.html', '어린 자녀가 있다면 아동기본수당의 연령과 지급 시점도 따로 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '장기요양등급_신청_연령별서류_방문조사_2026', 'slug': 'long-term-care-grade-assessment-application-2026', 'category': 'other', 'categoryLabel': '복지·생활', 'date': '2026-12-11', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.nhis.or.kr/static/html/wbda/c/wbdac02.html', 'ctaLabel': '공단의 장기요양인정 신청 안내 보기', 'ctaHeading': '연령에 맞는 첫 신청 서류를 확인하세요', 'ctaDescription': '국민건강보험공단 장기요양운영센터에 신청인의 나이와 가족 대리 여부를 알리고, 접수 방법과 의사소견서 준비 시점을 확인하세요.', 'related': [['/blog/family-caregiver-home-care-2026.html', '장기요양인정서를 받은 뒤 가족이 요양보호사로 방문요양을 제공하려면 이용 조건과 시간 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '통신판매업_폐업_등록면허세_면허분_2027', 'slug': 'license-registration-tax-online-store-closure-2027', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=11300000008', 'ctaLabel': '정부24 통신판매업 폐업신고 확인', 'ctaHeading': '통신판매업 폐업 처리 내역을 확인하세요', 'ctaDescription': '정부24나 접수기관에서 통신판매업 폐업 처리 상태를 확인하세요. 고지서를 받았다면 폐업사실증명과 함께 관할 시·군·구 세무부서에 문의할 수 있습니다.', 'related': [['/blog/business-closure-vat-deadline-2026.html', '폐업 뒤 마지막 부가가치세 신고기한과 남은 재고의 과세 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '2027_1학기_국가근로장학금_신청_서류_가구원동의', 'slug': 'national-work-study-scholarship-first-round-2027', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.kosaf.go.kr/ko/notice.do?mode=view&seqNo=21507', 'ctaLabel': '한국장학재단 1차 신청 공지 확인', 'ctaHeading': '국가근로장학금 1차 신청 상태를 확인하세요', 'ctaDescription': '한국장학재단 공지에서 1차 접수 시간과 신청·서류 안내를 확인하고, 소속 대학의 장학 게시판에서 희망근로지 일정을 찾아보세요.', 'related': [['/blog/national-scholarship-first-application-2027.html', '등록금 국가장학금도 신청했다면 1차 일정과 가구원 동의 상태를 확인하는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_출산크레딧_첫째_둘째_가입기간_2026', 'slug': 'national-pension-childbirth-credit-first-child-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.nps.or.kr/elctcvlcpt/comm/getOHAC0000M3.do?menuId=MN24001715', 'ctaLabel': '국민연금 가입내역·예상 연금액 확인', 'ctaHeading': '가입기간과 예상 연금액을 함께 확인하세요', 'ctaDescription': '국민연금공단에서 본인의 가입기간과 예상 연금액을 조회할 수 있습니다. 자녀별 인정기간과 부모 배분에 따라 수급 요건이 달라지면 공단에 확인하세요.', 'related': [['/blog/national-pension-catchup-tax-deduction.html', '보험료를 내고 과거 가입기간을 채우는 추납을 검토 중이라면, 납부한 해의 소득공제 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '2027_노인일자리_신청자격_지역별_모집마감', 'slug': 'senior-jobs-recruitment-2027', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.seniorro.or.kr/', 'ctaLabel': '노인일자리여기에서 지역 공고 찾기', 'ctaHeading': '주소지에서 참여할 수 있는 일을 찾으세요', 'ctaDescription': '노인일자리여기에서 시·군·구를 검색한 뒤 자격·접수기한·수행기관 연락처를 확인하세요. 온라인 제출 후 방문이나 면담이 필요한지도 문의하세요.', 'related': [['/blog/basic-pension-car-value-2026.html', '기초연금 수급 가능 여부도 알아보고 있다면 차량가액과 차령 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국세_카드납부_수수료_영세사업자_부가세_100만원_2026', 'slug': 'national-tax-card-payment-fee-small-business-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/vat.html', 'ctaLabel': '부가가치세 계산기 열기', 'ctaHeading': '예상 부가세부터 계산해 보세요', 'ctaDescription': '사업장의 과세유형과 매출·매입을 바탕으로 예상 세액을 살펴보세요. 실제 카드 수수료는 홈택스의 납부할 세액과 해당 요율로 계산합니다.', 'related': [['/blog/october-vat-preliminary-notice.html', '부가세 예정고지서를 받았다면 고지 세액과 매출 감소 시 예정신고 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전자기부금영수증_홈택스_연말정산_누락_2026', 'slug': 'electronic-donation-receipt-hometax-missing-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 계산기에서 예상 세액 확인', 'ctaHeading': '확인한 기부금으로 예상 세액을 비교하세요', 'ctaDescription': '공제 요건과 유형별 한도를 확인한 기부금으로 예상 소득세를 비교하세요. 회사에 실제로 반영된 금액은 연말정산 내역에서 확인합니다.', 'related': [['/blog/religious-donation-tax-credit-2026.html', '교회 등 종교단체 기부금의 영수증과 공제 한도를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직연금_디폴트옵션_만기_통지_4주_2주_2026', 'slug': 'retirement-pension-default-option-maturity-notice-2026', 'category': 'finance', 'categoryLabel': '금융·투자', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/retirement.html', 'ctaLabel': '퇴직소득세 계산기 열기', 'ctaHeading': '퇴직할 때 예상 세액을 확인하세요', 'ctaDescription': '퇴직급여와 근속기간으로 일시금 수령 시 예상하는 퇴직소득세를 계산합니다. 디폴트옵션 적용일과 현재 주문 상태는 금융회사의 계좌 안내에서 확인하세요.', 'related': [['/blog/retirement-pension-withdrawal-tax-2026.html', 'IRP에서 실제로 돈을 인출할 때는 별도로 연금수령한도와 한도 초과분의 세금을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속세_연부연납_분납_2000만원_납부액_2026', 'slug': 'inheritance-tax-extended-installments-eligibility-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '납부할 상속세를 먼저 계산해 보세요', 'ctaDescription': '상속재산과 채무, 공제액을 반영해 예상 세액을 구한 뒤 신고서의 납부세액으로 분납 가능액을 계산하세요.', 'related': [['/blog/inheritance-funeral-expense-deduction-2026.html', '납부세액을 계산하기 전에 장례비와 봉안시설 비용의 공제 한도와 증빙을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '일시적_2주택_취득세_종전주택_처분기한_2026', 'slug': 'temporary-two-home-acquisition-tax-disposal-deadline-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-12', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/acquisition', 'ctaLabel': '취득세 계산하기', 'ctaHeading': '새집의 예상 취득세는 얼마일까요?', 'ctaDescription': '주택 수와 조정대상지역 여부에 따라 예상 세율과 세액을 비교해 보세요. 계산기는 계약일과 계약금 지급 내역에 따른 경과규정 적용 여부까지 판단하지 않습니다.', 'related': [['/blog/inherited-home-acquisition-tax-2026.html', '두 번째 집을 상속으로 받았다면 매매와 다른 취득세율과 신고기한을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_미리보기_예상환급액_기납부세액_2026', 'slug': 'year-end-tax-preview-inputs-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '올해 급여와 이미 낸 세금으로 예상액 계산하기', 'ctaDescription': '계산기는 지방소득세를 포함해 정산액을 추정합니다. 기납부세액에도 소득세와 지방소득세를 합쳐 입력하세요. 적용하는 공제와 감면에 따라 공식 연말정산 결과와 다를 수 있습니다.', 'related': [['/blog/credit-card-deduction-25-percent.html', '총급여의 25%를 넘긴 카드 사용액이 소득공제액으로 어떻게 계산되는지 살펴봅니다.'], ['/blog/year-end-tax-installment-2026.html', '추가로 낼 세금이 있다면 분납이 가능한 금액과 신청 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '소득금액증명원_수입금액_근로소득금액_계산_2026', 'slug': 'income-certificate-receipts-vs-income-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '총급여로 근로소득세 예상액 확인하기', 'ctaDescription': '위 사례라면 연간 총급여 칸에 5천만 원을 입력하세요. 올해 받을 공제와 이미 낸 세금을 반영하면 2026년 귀속 연말정산 예상 환급액이나 추가 납부액을 확인할 수 있습니다.', 'related': [['/blog/year-end-tax-preview-inputs-2026.html', '급여명세서에서 총급여와 이미 낸 소득세를 구분해 연말정산 예상액을 점검하는 방법을 설명합니다.'], ['/blog/youth-butimok-jeonse-loan-renewal-2026.html', '청년 버팀목 전세대출 연장을 앞두고 소득이 올랐을 때 심사 항목과 금리가 어떻게 달라지는지 확인할 수 있습니다.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '첫만남이용권_사용기한_출생일_결제취소_2026', 'slug': 'first-meeting-voucher-expiry-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gimpo.go.kr/health/contents.do?key=7797', 'ctaLabel': '김포시보건소 사용기한 예시 확인하기', 'ctaHeading': '우리 아이의 첫만남이용권은 언제까지 쓸 수 있을까요?', 'ctaDescription': '김포시보건소의 첫만남이용권 안내에서 1월 1일생의 마지막 사용일 예시를 보고, 아이의 생년월일을 기준으로 두 돌 전날을 찾아보세요.', 'related': [['/blog/parent-benefit-daycare-difference-2026.html', '아이가 어린이집에 다닌다면 월령과 소속 반에 따라 부모급여 차액이 얼마나 되는지 확인하세요.'], ['/blog/postnatal-home-care-voucher-deadline-2026.html', '산모·신생아 건강관리 서비스를 이용할 때 신청 기한과 바우처 사용기한이 어떻게 다른지 살펴봅니다.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '육아휴직_6더하기6_순차사용_부모함께_급여_2026', 'slug': 'parental-leave-six-plus-six-sequential-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기 열기', 'ctaHeading': '휴직 전후 근무한 달의 실수령액 비교하기', 'ctaDescription': '부부 각자의 연봉으로 정상 근무하는 달의 예상 실수령액을 구해 휴직 중 가계 예산과 비교해 보세요. 이 계산기는 육아휴직급여나 통상임금을 계산하지 않습니다.', 'related': [['/blog/parental-leave-health-insurance-2026.html', '복직 후 첫 월급에서 휴직 기간의 건강보험료를 어떻게 정산하는지 확인할 수 있습니다.'], ['/blog/parental-reduced-hours-benefit-2026.html', '복직 후 육아를 위해 주당 근로시간을 10시간 줄이면 단축 급여가 얼마인지 계산해 볼 수 있습니다.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '사업자등록증_재발급_사업자등록증명_주소정정_2026', 'slug': 'business-registration-reissue-or-certificate-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=12100000016', 'ctaLabel': '정부24 사업자등록증명 발급 안내 보기', 'ctaHeading': '거래처에서 사업자등록증명을 요청했나요?', 'ctaDescription': '사업자등록증명을 제출하기로 했다면 정부24에서 신청 방법과 대리 신청에 필요한 서류를 확인하세요.', 'related': [['/blog/income-certificate-receipts-vs-income-2026.html', '소득금액증명도 함께 제출해야 한다면 서류에 표시된 수입금액과 소득금액이 왜 다른지 확인하세요.'], ['/blog/vat-business-card-registration-before-2026.html', '가게 비품을 산 뒤 사업용 신용카드를 등록했다면 등록 전 결제분도 부가세 공제를 받을 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속포기_한정승인_기산일_3개월_2026', 'slug': 'inheritance-renunciation-limited-acceptance-period-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '상속재산을 확인했다면 예상 상속세 계산하기', 'ctaDescription': '확인한 상속재산과 공제 항목을 입력해 예상 상속세를 살펴보세요. 계산기는 상속포기나 한정승인의 법적 요건을 판단하거나 신고 기한을 계산하지 않습니다.', 'related': [['/blog/inheritance-asset-lookup-deadline-2026.html', '금융기관 회신을 기다리고 있다면 안심상속 원스톱 서비스에서 조회할 수 있는 재산과 신청 기한을 확인해 보세요.'], ['/blog/inheritance-funeral-expense-deduction-2026.html', '장례비 영수증을 정리할 때 상속세 계산에서 어떤 비용을 얼마까지 공제할 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '양육비_선지급제_일부입금_3개월_평균_2026', 'slug': 'child-support-advance-partial-payment-2026', 'category': 'other', 'categoryLabel': '지원금', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.childsupport.or.kr/lay1/program/S1T135C138/part/part_01_03.do', 'ctaLabel': '양육비 선지급 자가진단 바로가기', 'ctaHeading': '직전 3개월의 월평균을 계산하셨나요?', 'ctaDescription': '양육비이행관리원 선지급 지원신청 페이지에서 자가진단으로 나머지 요건을 확인하고 신청 서류를 살펴보세요.', 'related': [['/blog/single-parent-child-support-income-threshold-2027.html', '한부모가족 아동양육비도 알아보고 있다면 2027년 기준 중위소득 66%와 가구의 소득인정액을 비교하는 방법을 확인하세요.'], ['/blog/education-benefit-income-threshold-2027.html', '학교에 다니는 자녀가 있다면 4인 가구 사례로 2027년 교육급여 소득 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '근로자_생활안정자금_혼례비_신청기한_2026', 'slug': 'worker-welfare-marriage-loan-application-period-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 계산기에서 원금균등상환 비교하기', 'ctaHeading': '거치 후 첫 달의 원금과 이자 계산하기', 'ctaDescription': '원금균등상환을 선택하고 융자액과 본인 부담 금리를 입력해 3년과 4년의 월별 납입액을 비교하세요. 거치기간 1년의 이자는 별도로 계산해야 합니다. 계산기는 융자 자격을 판정하지 않습니다.', 'related': [['/blog/marriage-tax-credit-100m-guide.html', '혼인신고를 한 해에 부부가 각각 결혼세액공제를 얼마나 받을 수 있는지 계산해 보세요.'], ['/blog/marriage-birth-gift-tax-deduction.html', '부모님이 결혼 자금을 보태 주셨다면 혼인신고일과 증여일을 기준으로 혼인·출산 증여재산공제 적용 여부를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '탄소중립포인트_녹색생활실천_전자영수증_누락_2026', 'slug': 'green-life-points-electronic-receipt-missing-2026', 'category': 'other', 'categoryLabel': '지원금', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://cpoint.or.kr/netzero/faq/nv_faqList.do?faqCl=FAQ_PT&p_faqCl=FAQ_PT&p_qestnCn=', 'ctaLabel': '녹색생활실천 포인트 공식 FAQ 보기', 'ctaHeading': '전자영수증 한 건만 실적에서 빠졌나요?', 'ctaDescription': '공식 FAQ에서 이용한 기업의 전자영수증 인정 조건과 카본페이 누락 실적 등록 방법을 확인하세요.', 'related': [['/blog/credit-point-refund-2026.html', '카드사가 적립해 준 포인트는 녹색생활실천과 별개입니다. 현금으로 바꿀 수 있는 금액과 계좌입금 시기를 확인하세요.'], ['/blog/cash-receipt-phone-registration.html', '연말정산 소득공제용 현금영수증은 녹색생활실천 전자영수증과 다른 제도입니다. 휴대전화번호 등록 방법과 빠진 내역을 찾는 순서를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_실버론_의료비_한도_2026', 'slug': 'nps-silver-loan-medical-expense-limit-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 계산기에서 원금균등상환액 확인하기', 'ctaHeading': '실버론 5년 상환 시 월별 원금과 이자 계산하기', 'ctaDescription': '예상 대부액과 금리를 입력하고 원금균등상환을 선택해 월별 납입액을 추정하세요. 거치기간과 분기별 금리 변동은 별도로 반영해야 합니다. 계산기는 실버론 신청 자격을 판정하지 않습니다.', 'related': [['/blog/catastrophic-medical-expense-support-2026.html', '병원비를 빌리기 전에 재난적의료비 지원 대상과 신청기한을 확인해 보세요.'], ['/blog/health-insurance-out-of-pocket-cap-2026.html', '한 해 동안 낸 진료비 중 본인부담상한제 적용 항목과 환급 대상 금액을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_군복무크레딧_전역일_2026', 'slug': 'nps-military-service-credit-end-date-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/insurance', 'ctaLabel': '4대보험 계산기로 본인부담액 확인하기', 'ctaHeading': '월급에서 국민연금 보험료로 얼마를 낼까?', 'ctaDescription': '월급을 입력해 직장인이 부담하는 국민연금 등 4대보험료를 추정해 보세요. 이 계산기로는 군복무크레딧 인정 기간, 추납 보험료, 노령연금액을 계산할 수 없습니다.', 'related': [['/blog/national-pension-continued-coverage-2026.html', '군복무크레딧을 더해도 가입기간이 10년에 못 미친다면 임의계속가입으로 부족한 기간을 채울 수 있는지 살펴보세요.'], ['/blog/national-pension-catchup-tax-deduction.html', '군복무 추납을 계획한다면 실제 납부한 보험료를 어느 해에 소득공제받는지 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자녀_주식_증여_상장주식_평가_2026', 'slug': 'child-gift-listed-shares-valuation-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기에 평가액 입력하기', 'ctaHeading': '상장주식 평가액으로 예상 증여세 계산하기', 'ctaDescription': '해당 종목의 종가 평균에 증여 수량을 곱한 금액을 직접 입력하세요. 증여세 계산기는 주가 평균을 산출하지 않습니다. 이전 증여 내역과 남은 공제 한도에 따라 실제 세액이 달라질 수 있습니다.', 'relatedImageAlt': {'/blog/parent-support-living-expenses-gift-tax.html': '‘부모님 생활비 증여세’ 문구 아래 장바구니 옆 식탁에서 딸이 어머니에게 봉투를 건네는 모습'}, 'normalizeRelatedAmounts': True, 'related': [['/blog/parent-support-living-expenses-gift-tax.html', '부모님께 드린 생활비와 용돈은 사용처에 따라 증여세 판단이 어떻게 달라지는지 살펴보세요.'], ['/blog/marriage-birth-gift-tax-deduction.html', '결혼이나 출산을 앞둔 자녀에게 주식을 증여한다면 추가 공제를 받을 수 있는 기간과 요건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_연기연금_부분연기_2026', 'slug': 'nps-partial-deferral-monthly-increase-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-income', 'ctaLabel': '연금소득세 계산기로 예상 세액 확인하기', 'ctaHeading': '연기한 국민연금을 다시 받으면 연금소득세는 얼마일까?', 'ctaDescription': '공적연금의 연간 과세대상 수령액 등을 입력해 예상 세액을 살펴보세요. 이 계산기로는 국민연금 연기액이나 실제 계좌 입금액을 확정할 수 없습니다.', 'related': [['/blog/pension-early-claim-reduction-2026.html', '예정보다 일찍 연금이 필요하다면 조기노령연금을 2년 앞당겨 받을 때 월액이 얼마나 줄어드는지 비교해 보세요.'], ['/blog/national-pension-continued-coverage-2026.html', '60세 이후에도 국민연금 가입기간이 10년에 못 미친다면 임의계속가입으로 부족한 기간을 채울 수 있는지 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '임신출산_진료비_다태아_추가신청_2026', 'slug': 'multiple-pregnancy-medical-voucher-extra-payment-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 예상 세액 계산하기', 'ctaHeading': '출산을 앞두고 연말 가계 예산 세우기', 'ctaDescription': '급여와 공제 내역을 입력해 연말정산 예상 세액을 가늠해 보세요. 근로소득세 계산기에서는 임신·출산 진료비 지원금이나 국민행복카드 잔액을 조회할 수 없습니다.', 'related': [['/blog/first-meeting-voucher-expiry-2026.html', '출생신고 뒤 첫만남이용권을 늦게 받았다면 언제까지 쓸 수 있는지 확인하세요.'], ['/blog/postnatal-home-care-voucher-deadline-2026.html', '산모·신생아 건강관리 서비스를 이용할 계획이라면 신청 시기와 본인부담금을 미리 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '기초연금_통신비_감면_2026', 'slug': 'basic-pension-mobile-bill-discount-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-13', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-income', 'ctaLabel': '연금소득세 계산기로 예상 세액 확인하기', 'ctaHeading': '은퇴 후 공적연금에서 세금을 떼면 얼마나 남을까?', 'ctaDescription': '은퇴 후 가계의 실수령액을 가늠할 때 과세 대상 공적연금의 예상 세액을 확인해 보세요. 기초연금액과 통신비 감면액은 계산하지 않습니다.', 'related': [['/blog/basic-pension-car-value-2026.html', '기초연금을 신청할 때 보유한 자동차의 차량가액이 소득인정액에 어떻게 반영되는지 살펴보세요.'], ['/blog/telecom-unclaimed-refund-2026.html', '통신사를 옮기거나 회선을 해지한 적이 있다면 이전 통신사에 남은 미환급금을 조회하는 방법을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연차수당_계산기_미사용_통상임금_기준월_2026', 'slug': 'unused-leave-pay-final-month-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/hourly-wage.html', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '하루 6시간과 8시간의 주급도 비교해 보세요', 'ctaDescription': '시급에 14000을 직접 입력하고 주 근무일수를 5일로 맞춘 뒤 하루 근로시간을 6시간과 8시간으로 바꿔 보세요. 주휴수당 포함 여부에 따라 예상 주급이 달라집니다. 미사용 연차수당과 선지급 차액은 본문 계산기에서 확인하세요.', 'related': [['/blog/unused-annual-leave-promotion-pay-2026.html', '연차를 쓰라는 서면을 받았다면 회사가 지켜야 할 사용촉진 절차와 수당 지급 조건을 확인하세요.'], ['/blog/annual-leave-monthly-accrual-under-one-year-2026.html', '입사한 지 1년이 안 됐다면 매달 생긴 연차를 언제까지 쓸 수 있는지 살펴보세요.'], ['/blog/annual-leave-long-service-extra-days-2027.html', '근속연수가 바뀌었다면 가산휴가를 포함한 연차 일수부터 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'inlineTool': 'unused-leave-pay', 'modified': '2027-01-02', 'relatedImageAlt': {'/blog/unused-annual-leave-promotion-pay-2026.html': '달력의 두 날짜가 파란색으로 표시된 책상과 연차사용촉진 수당 기준 문구', '/blog/annual-leave-monthly-accrual-under-one-year-2026.html': '탁상 달력과 사원증 옆에 1년 미만 연차 최대 11일이라고 적힌 이미지', '/blog/annual-leave-long-service-extra-days-2027.html': '‘연차 16일 언제부터?’ 문구와 야자수가 그려진 달력, 노란 여행 가방을 담은 AI 삽화'}},
    {'file': '아이돌봄서비스_시간제_비용_평일3시간_2026', 'slug': 'childcare-hourly-basic-comprehensive-cost-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉으로 월 실수령액 계산하기', 'ctaHeading': '월 실수령액으로 돌봄 예산 세우기', 'ctaDescription': '매달 받는 급여에서 돌봄비가 얼마나 차지할지 가늠해 보세요. 연봉 실수령액 계산기에서는 아이돌봄서비스 요금이나 정부지원액을 계산할 수 없습니다.', 'related': [['/blog/hourly-childcare-fee-reservation-2026.html', '어린이집에 잠시 맡기는 방법도 고려하고 있다면 시간제보육 요금과 월 지원 시간을 확인해 보세요.'], ['/blog/parental-reduced-hours-benefit-2026.html', '퇴근을 앞당겨 하교 시간에 맞추려면 육아기 근로시간을 주 10시간 줄였을 때 받을 급여도 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '주휴수당_계산기_퇴사주_마지막출근일_2026', 'slug': 'weekly-holiday-pay-final-week-resignation-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/hourly-wage.html', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '내 근무시간으로 주급 계산하기', 'ctaDescription': '별도 시급 계산기의 최저시급 적용 버튼은 2026년 기준입니다. 본인의 통상시급을 직접 입력하고 근무시간에 맞춰 예상 주급을 확인하세요.', 'related': [['/blog/weekly-pay-four-week-scheduled-hours-2027.html', '주마다 근무시간이 다르다면 4주간 일하기로 한 시간을 합산해 주 15시간 요건을 확인해 보세요.'], ['/blog/severance-calculator-last-working-day-2026.html', '퇴직금을 계산할 때 마지막 출근일과 퇴직일 중 어떤 날짜를 입력해야 하는지 연말 퇴직 사례로 확인할 수 있습니다.'], ['/blog/variable-pay-wage-statement-calculation-2026.html', '마지막 급여가 예상과 다르다면 임금명세서에서 수당별 금액과 계산 방법을 찾아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'inlineTool': 'weekly-holiday-final', 'modified': '2027-01-02', 'relatedImageAlt': {'/blog/weekly-pay-four-week-scheduled-hours-2027.html': '‘주휴수당 59시간 vs 60시간’ 문구 옆에서 근무표를 보는 카페 직원을 그린 AI 삽화', '/blog/severance-calculator-last-working-day-2026.html': '짙은 청록색 바탕에 ‘퇴직금 계산기’와 ‘퇴직일 입력’이 적혀 있고 작은 계산기 옆 탁상달력이 12월 31일에서 1월 1일로 넘어가는 그림', '/blog/variable-pay-wage-statement-calculation-2026.html': '왼쪽에 ‘임금명세서’와 ‘입금액만?’이 두 줄로 적혀 있고 오른쪽에 급여 내역이 적힌 종이와 돋보기, 작은 시계가 있는 입체 그림'}},
    {'file': '기저귀_바우처_신청기간_60일_지원개월_2026', 'slug': 'diaper-voucher-sixty-day-application-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기로 예상 월급 확인하기', 'ctaHeading': '월급에 맞춰 육아용품 예산 세우기', 'ctaDescription': '바우처로 결제할 수 있는 금액을 뺀 기저귀 값과 다른 육아용품 비용을 예상 월급과 비교해 보세요. 계산기로는 바우처 지원 자격을 판정할 수 없습니다.', 'related': [['/blog/first-meeting-voucher-expiry-2026.html', '출생 후 첫만남이용권을 늦게 받았다면 잔액을 언제까지 쓸 수 있는지 만료일 계산법을 확인해 보세요.'], ['/blog/parent-benefit-daycare-difference-2026.html', '아이가 어린이집에 다니기 시작하면 월령과 반에 따라 부모급여 차액이 얼마나 남는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_인적공제_기숙사_동생_취학_일시퇴거_2026', 'slug': 'year-end-tax-sibling-college-temporary-absence-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#other/progressive-tax', 'ctaLabel': '누진세 속산표에서 세율 확인하기', 'ctaHeading': '내 과세표준에는 몇 퍼센트의 세율이 적용될까요?', 'ctaDescription': '동생에 대한 기본공제 150만 원을 반영하기 전과 후의 과세표준을 누진세 속산표에서 찾아보세요. 두 금액에 적용되는 세율이 같은지 비교할 수 있습니다.', 'related': [['/blog/year-end-tax-dependent-data-consent-2026.html', '동생의 연말정산 간소화 자료를 조회하려면 홈택스에서 부양가족 자료제공 동의를 신청하는 순서를 확인해 보세요.'], ['/blog/foreign-stock-dependent-deduction-2026.html', '동생이 해외주식을 팔았다면 양도소득이 부양가족의 연간 소득금액 100만 원 기준에 어떻게 반영되는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '숨은보험금_찾기_만기보험금_이자_계산_2026', 'slug': 'unclaimed-insurance-maturity-interest-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/interest-dividend', 'ctaLabel': '이자·배당소득세 계산기로 예금 이자 확인하기', 'ctaHeading': '보험금 수령 후 일반예금의 세후 이자 비교', 'ctaDescription': '보험금을 받은 뒤 일반예금에 넣을 때 예상되는 세전 예금 이자로 세후 이자를 추정해 보세요. 보험금과 보험계약의 적립이자는 계산 대상에서 제외합니다.', 'related': [['/blog/dormant-deposit-online-payment-2026.html', '서민금융진흥원에 출연된 휴면보험금이 있다면 휴면예금 찾아줌에서 온라인으로 지급을 신청할 수 있는 조건을 확인해 보세요.'], ['/blog/insurance-policy-loan-interest-2026.html', '보험계약대출을 이용 중이라면 대출금과 이용 일수에 따라 부담하는 이자가 얼마인지 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '가족돌봄휴직_90일_가족돌봄휴가_분할_2026', 'slug': 'family-care-leave-combined-day-limit-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기에서 평소 월급 확인하기', 'ctaHeading': '돌봄 기간에 필요한 생활비는 평소 월급의 얼마일까요?', 'ctaDescription': '연봉을 입력해 평소 월 실수령액을 추정한 뒤 돌봄 기간에 필요한 생활비와 간병비를 합한 예산과 비교해 보세요. 휴직 중 임금 지급 여부와 금액은 회사에 따로 확인하세요.', 'related': [['/blog/long-term-care-grade-assessment-application-2026.html', '퇴원 후 어머니가 집에서 장기요양 서비스를 받으실 수 있도록 등급 신청 서류와 방문조사 때 설명할 일상생활의 어려움을 정리해 보세요.'], ['/blog/family-caregiver-home-care-2026.html', '요양보호사 자격이 있는 가족이 직접 돌볼 계획이라면 가족요양 급여가 하루 60분 또는 90분으로 인정되는 조건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '소액임차인_최우선변제_서울_배당요구_종기_2026', 'slug': 'small-tenant-auction-priority-limits-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '부동산 중개수수료 상한 계산하기', 'ctaHeading': '새 집을 계약할 때 중개보수는 얼마나 들까요?', 'ctaDescription': '배당요구와 권리 보전 절차를 확인한 뒤 이사 예산을 잡을 때 새 집의 전세금이나 월세 조건을 입력해 보세요. 이 계산기는 새 임대차계약의 중개보수 상한을 추정하며 경매 배당액은 계산하지 않습니다.', 'related': [['/blog/move-in-fixed-date-lease-priority.html', '일반 우선변제권의 순위를 따질 때 전입신고일과 확정일자가 각각 어떤 역할을 하는지 확인하세요.'], ['/blog/leasehold-registration-order-2026.html', '계약이 끝났는데 보증금을 돌려받지 못해 임차권등기명령을 신청하려면 등록면허세와 송달료 등 먼저 낼 비용을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '휴일근로수당_공휴일_10시간_월급제_2026', 'slug': 'holiday-work-over-eight-hours-pay-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기로 평소 월급 추정하기', 'ctaHeading': '평소 월급으로 한 달 생활비 계획하기', 'ctaDescription': '연봉을 기준으로 세금과 사회보험료를 뺀 월 실수령액을 가늠해 보세요. 시간급 통상임금과 휴일근로수당은 급여명세서의 계산 내역에서 확인하세요.', 'related': [['/blog/unused-leave-pay-final-month-2026.html', '쓰지 못한 연차가 있다면 연차수당 계산에 어느 달의 통상임금을 적용하는지 확인해 보세요.'], ['/blog/weekly-holiday-pay-final-week-resignation-2026.html', '퇴사를 앞두고 있다면 마지막 출근일과 근로계약 종료일에 따라 퇴사하는 주의 주휴수당이 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전세보증금_반환소송_지급명령_이의신청_2026', 'slug': 'lease-deposit-payment-order-objection-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '새 집의 중개보수 상한 계산하기', 'ctaHeading': '다음 집을 계약할 때 중개보수는 얼마나 들까요?', 'ctaDescription': '이사 예산을 짤 때 새 임대차계약의 보증금과 월세를 입력해 중개보수 상한을 추정해 보세요. 법원에 낼 비용이나 돌려받을 전세보증금은 계산하지 않습니다.', 'related': [['/blog/rent-tacit-renewal-tenant-notice-2026.html', '전세계약이 묵시적으로 갱신됐다면 집주인이 해지 통보를 받은 날을 기준으로 계약이 언제 끝나는지 확인하세요.'], ['/blog/leasehold-registration-order-2026.html', '보증금을 돌려받기 전에 이사해야 한다면 임차권등기명령 신청 비용과 이사 전 확인할 사항을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '장애인_주차구역_과태료_주차방해_2026', 'slug': 'disabled-parking-obstruction-fines-2026', 'category': 'fines', 'categoryLabel': '과태료', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#fines/parking', 'ctaLabel': '일반 도로 주정차 과태료 비교하기', 'ctaHeading': '일반 도로에서 주정차를 위반했다면', 'ctaDescription': '계산기로 일반 도로의 주정차 위반 과태료를 비교해 보세요. 장애인전용주차구역의 위반 여부와 감경 금액은 관할 행정청의 통지 내용을 기준으로 확인하세요.', 'related': [['/blog/parking-violation-fine.html', '일반 도로와 어린이보호구역에서 주정차를 위반했을 때 과태료가 어떻게 달라지는지 비교해 보세요.'], ['/blog/disabled-vehicle-tax-exemption-2026.html', '장애인과 가족이 자동차를 공동명의로 등록할 때 자동차세 면제에 필요한 요건을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_분할연금_혼인기간_선청구_2026', 'slug': 'nps-divorce-advance-claim-marriage-period-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-income', 'ctaLabel': '공적연금 예상 세금 비교하기', 'ctaHeading': '공적연금 수령액에 따라 예상 세금은 얼마나 달라질까요?', 'ctaDescription': '예상하는 공적연금 수령액을 바꿔 가며 세금을 비교해 보세요. 분할연금 수급자격을 판정하거나 분할액을 계산하는 기능은 없습니다.', 'related': [['/blog/divorce-property-division-tax.html', '이혼하면서 부동산을 나눴다면 재산분할로 집을 넘기거나 받을 때 어떤 세금이 생기는지 확인하세요.'], ['/blog/pension-early-claim-reduction-2026.html', '본인의 노령연금을 앞당겨 받을 계획이라면 조기노령연금 신청 시기에 따라 월 수령액이 얼마나 줄어드는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '긴급복지_생계지원금_배우자_실직_소득기준_2026', 'slug': 'emergency-welfare-job-loss-conditions-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉으로 월 실수령액 계산하기', 'ctaHeading': '남은 월급으로 한 달 생활비 계획하기', 'ctaDescription': '매달 실제로 쓸 수 있는 급여를 추정해 월세와 식비 예산을 짜 보세요. 긴급복지 소득 기준과 비교할 가구소득은 담당 기관에서 확인하세요.', 'related': [['/blog/unemployment-recognition-job-activity-evidence-2026.html', '실업급여를 신청했다면 온라인 특강이 구직활동으로 인정되는 범위와 준비할 증빙을 확인해 보세요.'], ['/blog/livelihood-benefit-eligibility-2027.html', '긴급복지 생계지원과 별도 제도인 2027년 기초생활보장 생계급여의 소득인정액과 지급액 계산법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '주택연금_초기보증료_해지_환급_3년_5년_2026', 'slug': 'housing-pension-upfront-guarantee-refund-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-14', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '일반 대출 상환 방식별 월 납입액 비교하기', 'ctaHeading': '해지 자금을 따로 빌리면 매달 얼마나 갚을까요?', 'ctaDescription': '별도로 빌릴 금액과 금리, 대출기간을 입력해 상환 방식에 따른 월 납입액과 총이자를 비교해 보세요. 이 계산기로는 주택연금 보증료나 해지 환급액을 계산할 수 없습니다.', 'related': [['/blog/housing-pension-residence-exception-2026.html', '요양시설 입소 때문에 주택연금 해지를 고민한다면 집을 비워도 실거주 예외를 인정받을 수 있는 조건을 확인하세요.'], ['/blog/pension-early-claim-reduction-2026.html', '주택연금 해지 후 생활비를 마련하려고 국민연금을 앞당겨 받을 계획이라면 신청 시기에 따라 매달 받는 금액이 얼마나 줄어드는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직금_계산기_퇴직일_입력_1년_2026', 'slug': 'severance-calculator-last-working-day-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '퇴직금 계산기에서 근속기간 확인하기', 'ctaHeading': '내 근속기간에는 마지막 날까지 들어갔을까요?', 'ctaDescription': '입사일과 퇴사일, 최근 3개월의 세전 급여를 입력하세요. 결과의 근속기간을 회사 정산 내역과 대조하고 예상 퇴직금도 확인할 수 있습니다.', 'related': [['/blog/severance-irp-payment-exceptions-2026.html', '예상 퇴직금을 확인했다면 세전 금액과 퇴직 당시 나이에 따라 일반 통장으로 받을 수 있는지 살펴보세요.'], ['/blog/unused-leave-pay-final-month-2026.html', '퇴직을 앞두고 연차가 남아 있다면 급여가 오른 뒤 미사용 연차수당과 미리 받은 금액의 차이를 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '스케일링_보험_연1회_시술일_2026', 'slug': 'annual-scaling-insurance-calendar-year-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기에 의료비 입력하기', 'ctaHeading': '올해 의료비를 반영한 연말정산 예상 세액은?', 'ctaDescription': '근로소득세 계산기에 총급여를 적고 ‘의료비 지출’란에 공제 대상 의료비를 입력하세요. 계산 결과는 연말정산 예상치이며 스케일링 보험 적용 여부와 진료비는 치과에서 확인할 수 있습니다.', 'related': [['/blog/national-health-checkup-extension-2026.html', '국가건강검진도 연말까지 받기 어렵다면 검진 기한이 지난 뒤 대상자 추가 등록을 신청하는 방법을 살펴보세요.'], ['/blog/medical-expense-tax-credit-3-percent.html', '연말정산에 의료비를 반영할 때 총급여의 3%와 받은 실손보험금을 어떻게 계산에 넣는지 예시로 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '증여세_신고방법_12월_현금_신고납부기한_2026', 'slug': 'cash-gift-tax-filing-deadline-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기로 예상 세액 확인하기', 'ctaHeading': '신고세액공제를 받으면 얼마를 낼까요?', 'ctaDescription': '증여받은 금액을 입력하고 신고세액공제 항목을 체크했을 때와 해제했을 때의 예상 세액을 비교해 보세요. 계산기는 세액만 추정하므로 신고와 납부는 별도로 진행하세요.', 'related': [['/blog/parent-support-living-expenses-gift-tax.html', '부모님께 매달 보내는 돈을 부모님이 생활비로 쓸 때와 적금에 넣을 때 증여세 판단이 어떻게 달라지는지 살펴보세요.'], ['/blog/family-loan-promissory-note-gift-tax.html', '부모님께 전세금을 빌렸다면 차용증과 상환 내역으로 대여 사실을 어떻게 입증하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/parent-support-living-expenses-gift-tax.html': '‘부모님 생활비 증여세’ 문구 아래 딸이 어머니에게 봉투를 건네고 식탁에 장바구니가 놓인 그림'}},
    {'file': '운전면허_적성검사_기존_갱신기간_2026', 'slug': 'driver-license-birthday-renewal-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/vehicle-tax', 'ctaLabel': '자동차세 예상액 계산하기', 'ctaHeading': '연말 차량 예산에 자동차세는 얼마를 잡을까?', 'ctaDescription': '자가용을 보유하고 있다면 연말 예산을 세울 때 예상 자동차세도 따로 확인하세요. 자동차세 계산기에서는 면허 갱신 수수료나 적성검사 과태료를 계산할 수 없습니다.', 'related': [['/blog/vehicle-inspection-late-fee-2026.html', '차량의 정기검사 기한도 지났다면 검사 지연일에 따라 과태료가 어떻게 달라지는지 확인하세요.'], ['/blog/national-health-checkup-extension-2026.html', '올해 국가건강검진을 받기 어렵다면 12월 31일이 지난 뒤 검진 연장을 신청하는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건강보험_피부양자_등록_퇴직후_90일_취득일_2026', 'slug': 'health-dependent-registration-effective-date-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/insurance', 'ctaLabel': '직장인 4대보험료 예상액 계산하기', 'ctaHeading': '직장인 자녀의 급여에서 빠지는 보험료는 얼마일까요?', 'ctaDescription': '월급을 기준으로 직장인 본인이 부담할 4대보험료를 추정해 보세요. 이 계산기로는 부모님의 피부양자 자격과 취득일을 판정하거나 지역보험료 정산액을 계산할 수 없습니다.', 'related': [['/blog/dividend-health-insurance-dependent.html', '부모님이 배당금을 받는다면 연 소득과 재산 과세표준을 함께 적용해 피부양자 요건을 판단하는 예시를 살펴보세요.'], ['/blog/health-insurance-continuation-after-resignation.html', '부모님이 퇴직 후 임의계속가입을 검토한다면 첫 지역보험료 납부기한을 기준으로 신청 기한을 계산하는 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/dividend-health-insurance-dependent.html': '‘배당금과 피부양자’ 문구와 가족을 감싼 방패, 금화와 집 그림'}},
    {'file': '실업급여_수급기간_퇴직6개월_신청_2026', 'slug': 'unemployment-benefits-late-claim-window-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '예상 퇴직금 계산하기', 'ctaHeading': '퇴직 후 생활비에 반영할 퇴직금은 얼마일까?', 'ctaDescription': '근속기간과 평균임금을 기준으로 퇴직금 예상액을 확인하세요. 퇴직금 계산기는 실업급여 금액이나 수급기간을 계산하지 않습니다.', 'related': [['/blog/unemployment-recognition-job-activity-evidence-2026.html', '첫 실업인정일을 앞두고 있다면 온라인 특강의 인정 범위와 입사 지원 증빙을 확인하세요.'], ['/blog/unemployment-sickness-benefit-claim-2026.html', '실업 신고 후 질병으로 구직활동을 쉬었다면 상병급여의 지급일수와 청구기한을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '고속도로_통행료_미납_부가통행료_10배_2026', 'slug': 'unpaid-highway-toll-surcharge-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/overdue', 'ctaLabel': '자동차세 미납 가산금 계산하기', 'ctaHeading': '자동차세 납부기한도 지났다면 가산금은 얼마일까요?', 'ctaDescription': '별도의 자동차세 미납 가산금 계산기에서 자동차세를 늦게 낼 때 추가로 부담할 금액을 추정할 수 있습니다. 고속도로 미납 통행료와 부가통행료는 계산 대상에서 제외됩니다.', 'related': [['/blog/vehicle-inspection-late-fee-2026.html', '자동차 검사 기한을 놓쳤다면 검사가 늦어진 일수에 따라 과태료가 어떻게 달라지는지 확인하세요.'], ['/blog/december-vehicle-tax-payment-2026.html', '12월 자동차세 납부 조회 결과가 0건이라면 추가로 낼 세금이 있는지 확인하는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속인_금융거래_조회_사망자_계좌_자동이체_2026', 'slug': 'inherited-account-autopay-restrictions-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '상속세 계산기로 예상 세액 확인하기', 'ctaHeading': '조회한 재산을 합치면 예상 상속세는 얼마일까요?', 'ctaDescription': '예금과 다른 상속재산을 함께 정리해 예상 세액을 계산해 보세요. 미납 요금의 공제 가능 여부는 별도로 확인해야 합니다.', 'related': [['/blog/inheritance-asset-lookup-deadline-2026.html', '금융거래 외에 다른 재산도 함께 조회하려면 안심상속 신청 기한을 먼저 확인하세요.'], ['/blog/inheritance-renunciation-limited-acceptance-period-2026.html', '부모님 채무가 걱정된다면 상속포기와 한정승인의 3개월을 언제부터 세는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '부당해고_구제신청_기한_해고통지서_수령일_2026', 'slug': 'unfair-dismissal-relief-deadline-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '예상 퇴직금 계산하기', 'ctaHeading': '퇴직금 예상액도 확인하려면 어떻게 할까요?', 'ctaDescription': '부당해고 구제신청과 별개로 퇴직금 계산기에서 근무 기간과 임금 자료를 바탕으로 예상 퇴직금을 계산할 수 있습니다.', 'related': [['/blog/dismissal-notice-pay-2026.html', '해고예고수당을 계산할 때 30일분 통상임금을 구하는 방법과 계속근로기간 3개월 기준을 확인하세요.'], ['/blog/severance-calculator-last-working-day-2026.html', '퇴직금 계산기에 날짜를 입력하기 전 마지막 근무일과 퇴직일을 어떻게 구분하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '육아휴직_퇴직금_근속기간_평균임금_2026', 'slug': 'childcare-leave-severance-service-period-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '퇴직금 계산기로 재직일수 확인하기', 'ctaHeading': '휴직 기간을 포함하면 재직일수는 며칠일까요?', 'ctaDescription': '입사일, 퇴사일, 최근 3개월 급여를 입력해 총 재직일수를 대조하세요. 계산기는 퇴직 직전 3개월의 일수를 자동으로 계산하며 법정 육아휴직에 따른 평균임금 산정 특례는 반영하지 않습니다.', 'related': [['/blog/severance-calculator-last-working-day-2026.html', '마지막 재직일과 퇴직일 중 어느 날짜를 계산기에 입력해야 하는지 확인해 보세요.'], ['/blog/severance-irp-payment-exceptions-2026.html', '퇴직금을 받을 때 IRP 계좌로 이전하지 않아도 되는 경우를 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건강보험_환급금_보험료_이중납부_충당_2026', 'slug': 'health-insurance-overpayment-offset-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/insurance', 'ctaLabel': '월 4대보험료 계산하기', 'ctaHeading': '직장가입자의 월 4대보험료는 얼마일까요?', 'ctaDescription': '4대보험 계산기로 직장가입자의 월 보험료를 추산할 수 있습니다. 이중납부한 건강보험료의 환급액은 계산할 수 없습니다.', 'related': [['/blog/nhis-overdue-premium-installment-plan-2026.html', '과오납금을 충당한 뒤에도 건강보험료 체납액이 남았다면 분할납부 신청 요건과 절차를 확인하세요.'], ['/blog/health-insurance-out-of-pocket-cap-2026.html', '병원비를 많이 냈다면 본인부담상한제를 통해 어떤 의료비를 돌려받을 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '야간수당_계산_휴게시간_밤10시_아침6시_2026', 'slug': 'night-work-break-pay-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기로 기본 일급 확인하기', 'ctaHeading': '하루 근로시간으로 계산한 기본 일급은 얼마일까요?', 'ctaDescription': '시급과 실제로 일한 시간을 입력해 기본 일급을 확인하세요. 야간에 일한 시간은 직접 구분해 가산액을 따로 더하세요.', 'related': [['/blog/holiday-work-over-eight-hours-pay-2026.html', '공휴일에 10시간 일했다면 월급 외에 받을 휴일근로수당을 계산해 보세요.'], ['/blog/weekly-holiday-pay-final-week-resignation-2026.html', '금요일에 마지막으로 출근했다면 퇴사하는 주의 주휴수당을 받을 수 있는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동차_의무보험_과태료_미가입_12일_2026', 'slug': 'mandatory-auto-insurance-gap-penalty-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/vehicle-tax', 'ctaLabel': '자동차세 예상액 계산하기', 'ctaHeading': '올해 자동차세로 얼마를 따로 잡아 둘까요?', 'ctaDescription': '자동차세 계산기로 차를 보유하는 동안 낼 세금을 미리 계산해 보세요. 의무보험 미가입 과태료는 계산 대상에서 제외됩니다.', 'related': [['/blog/vehicle-inspection-late-fee-2026.html', '정기검사 기한도 지났다면 지연 일수에 따라 자동차 검사 과태료가 4만 원에서 60만 원까지 어떻게 달라지는지 확인하세요.'], ['/blog/vehicle-tax-scrap-refund-2026.html', '차를 폐차했다면 말소등록일을 기준으로 이미 낸 자동차세 중 얼마를 돌려받을 수 있는지 일할계산 예시로 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건강보험_임플란트_평생2개_잔여개수_2026', 'slug': 'dental-implant-lifetime-benefit-limit-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 연말정산 계산기에 의료비 반영하기', 'ctaHeading': '연말정산에 반영할 의료비가 있나요?', 'ctaDescription': '공제 대상 금액을 ‘의료비 지출’에 입력하세요. 이 계산기는 임플란트 급여 개수와 본인부담금을 산정하지 않습니다.', 'related': [['/blog/annual-scaling-insurance-calendar-year-2026.html', '12월에 스케일링을 받았다면 연 1회 기준이 언제 다시 시작되는지 확인하세요.'], ['/blog/health-insurance-out-of-pocket-cap-2026.html', '연간 병원비 중 본인부담상한제 계산에 들어가는 항목과 제외되는 비용을 구분해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '장애인연금_65세_기초연금_별도_신청_부가급여_2026', 'slug': 'disability-pension-age-65-transition-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-15', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-income', 'ctaLabel': '연금소득세 예상액 계산하기', 'ctaHeading': '과세 대상 연금소득이 따로 있으신가요?', 'ctaDescription': '장애인연금과 기초연금은 계산에서 제외하세요. 별도로 받는 과세 대상 연금소득에 대한 예상 세액을 확인할 때 참고할 수 있습니다.', 'related': [['/blog/basic-pension-mobile-bill-discount-2026.html', '기초연금 수급자로 선정됐다면 휴대폰 요금이 월 3만 3,000원일 때 통신비를 얼마나 감면받을 수 있는지 살펴보세요.'], ['/blog/national-pension-disability-first-treatment-2026.html', '국민연금 장애연금을 알아보는 분은 처음 진료받은 날과 진단서를 발급받은 날이 다를 때 어떤 날짜를 기준으로 삼는지 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건강보험_자격득실확인서_납부확인서_발급_차이_2026', 'slug': 'health-insurance-qualification-vs-payment-certificate-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/insurance', 'ctaLabel': '4대보험료 예상액 계산하기', 'ctaHeading': '새 직장에서 월급을 받으면 보험료는 얼마나 빠질까요?', 'ctaDescription': '월급을 입력해 4대보험료 중 본인이 부담할 금액을 추정해 보세요. 실제 납부 내역 확인과 증명서 발급은 정부24에서 신청하세요.', 'related': [['/blog/income-certificate-receipts-vs-income-2026.html', '은행에서 소득금액증명원도 요청했다면 총급여와 소득금액이 왜 다르게 찍히는지 예시로 확인해 보세요.'], ['/blog/health-dependent-registration-effective-date-2026.html', '퇴사 후 가족의 건강보험 피부양자로 등록했다면 신고 시점에 따라 자격을 언제부터 인정받는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '실업급여_조건_180일_주5일_피보험단위기간_2026', 'slug': 'unemployment-benefit-180-paid-days-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/hourly-wage.html', 'ctaLabel': '시급 계산기로 주휴수당 비교하기', 'ctaHeading': '유급 주휴일 하루가 주급에 얼마나 반영될까요?', 'ctaDescription': '시급과 근무시간을 입력하고 주휴수당 포함 여부를 바꿔 주급 차이를 비교하세요. 이 계산기로는 실제 유급 여부나 피보험단위기간, 구직급여 수급자격을 판정할 수 없습니다.', 'related': [['/blog/unemployment-benefits-late-claim-window-2026.html', '180일을 채웠다면 퇴사 후 신청을 미룰 때 구직급여를 받을 수 있는 기간이 어떻게 달라지는지 살펴보세요.'], ['/blog/unemployment-benefit-seven-day-waiting-2026.html', '실업 신고를 마쳤다면 주말을 포함해 대기기간 7일을 언제부터 세는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'normalizeRelatedAmounts': True, 'modified': '2027-01-01', 'relatedImageAlt': {'/blog/unemployment-benefits-late-claim-window-2026.html': '진한 남색 바탕에 달력과 모래시계가 놓인 그림과 ‘실업급여 180일 다 받을까?’ 문구', '/blog/unemployment-benefit-seven-day-waiting-2026.html': '보라색 배경에 ‘실업급여 대기기간 7일’ 문구와 탁상달력, 모래시계가 보이는 그림'}},
    {'file': '근로소득_원천징수영수증_발급기한_중도퇴사_급여지급일_2026', 'slug': 'earned-income-withholding-receipt-last-pay-deadline-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 연말정산 예상 세액 계산하기', 'ctaHeading': '이직 전후의 급여를 합산하면 세금은 얼마일까요?', 'ctaDescription': '근로소득세 연말정산 계산기에 두 직장의 급여 합계와 공제 항목을 입력해 예상 세액을 확인해 보세요. 원천징수영수증은 급여를 지급한 회사에 요청하세요.', 'related': [['/blog/mid-year-resignation-tax-settlement.html', '중도퇴사 후 재취업 여부에 따라 연말정산 절차가 어떻게 달라지는지 환급액 계산 예시와 5월 신고 기준을 함께 살펴보세요.'], ['/blog/dual-job-tax-settlement-2026.html', '두 직장에 동시에 다닌다면 근로소득을 합산하는 방법과 5월 신고가 필요한 경우를 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '여권_발급_비용_4인_가족_26면_58면_2026', 'slug': 'passport-fee-adult-child-pages-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/customs', 'ctaLabel': '해외직구 관세와 부가세 추정하기', 'ctaHeading': '여행용품을 해외직구로 주문하면 관세는 얼마일까?', 'ctaDescription': '여행 준비물을 해외 쇼핑몰에서 주문해 국내로 배송받을 때 예상 세액을 계산해 보세요. 이 계산기는 여권 발급 비용과 여행자 휴대품 세금은 계산하지 않습니다.', 'related': [['/blog/departure-fee-refund-2026.html', '항공권을 예매했다면 발권일과 출국일에 따라 국제질병퇴치기금 1,000원을 돌려받을 수 있는지 확인해 보세요.'], ['/blog/duty-free-bag-arrival-tax.html', '면세점에서 가방을 구입할 계획이라면 입국 시 여행자 면세 한도와 자진신고에 따른 세금 계산 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동차등록증_재발급_정부24_사본_원본_수수료_2026', 'slug': 'vehicle-registration-certificate-copy-or-original-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/vehicle-tax', 'ctaLabel': '연간 자동차세 예상액 계산하기', 'ctaHeading': '내 차의 배기량으로 계산한 연간 자동차세는 얼마일까요?', 'ctaDescription': '자동차등록증에서 승용차의 배기량을 확인한 뒤 자동차세 계산기에 입력해 연간 세액을 추정해 보세요. 실제 납부액은 고지서에서 확인하세요. 계산기에서는 등록증을 재발급할 수 없습니다.', 'related': [['/blog/vehicle-tax-sale-refund.html', '자동차세를 연납한 뒤 차를 팔았다면 이전등록일을 기준으로 환급액을 어떻게 계산하는지 살펴보세요.'], ['/blog/vehicle-inspection-late-fee-2026.html', '자동차 검사 기한을 넘겼다면 지연 일수에 따라 과태료가 얼마나 달라지는지 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_부양가족_자녀_알바_두곳_총급여_2026', 'slug': 'dependent-child-two-part-time-jobs-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '연말정산 계산기로 예상 세액 확인하기', 'ctaHeading': '자녀 기본공제를 반영하면 부모의 예상 세액은 얼마일까?', 'ctaDescription': '자녀의 나이와 생계, 소득 요건은 별도로 확인하세요. 공제 대상을 정한 뒤 연말정산 계산기에 부모 본인의 총급여와 공제 내역을 입력하면 예상 세액을 계산할 수 있습니다.', 'related': [['/blog/year-end-tax-dependent-data-consent-2026.html', '자녀의 연말정산 간소화 자료를 부모가 조회하려면 홈택스에서 자료제공동의를 신청하는 순서를 확인하세요.'], ['/blog/foreign-stock-dependent-deduction-2026.html', '자녀가 해외주식도 팔았다면 양도소득금액이 부양가족 소득 요건에 어떤 영향을 주는지 계산 예시로 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '이직확인서_처리기간_발급요청서_고용센터_10일_2026', 'slug': 'employment-separation-certificate-ten-day-request-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '예상 퇴직금 계산하기', 'ctaHeading': '퇴직금은 얼마나 받을 수 있을까요?', 'ctaDescription': '이직확인서 발급과 별개로, 근무 기간과 퇴직 전 임금을 입력해 퇴직금을 추정할 수 있습니다. 실제 지급액은 회사의 퇴직금 정산 내역과 비교해 보세요.', 'related': [['/blog/unemployment-benefits-late-claim-window-2026.html', '실업급여 신청이 늦어졌다면 퇴사 후 6개월이 지난 사례로 실제 급여를 받을 수 있는 기간을 확인해 보세요.'], ['/blog/unemployment-benefit-180-paid-days-2026.html', '주 5일 근무자의 유급휴일과 무급휴무일을 구분해 실업급여 요건인 180일을 어떻게 세는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '계약갱신청구권_전세_만료_3개월_기간_2026', 'slug': 'home-lease-renewal-request-window-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '부동산 중개보수 계산하기', 'ctaHeading': '새 집을 구할 때 중개보수는 얼마나 들까?', 'ctaDescription': '이사할 집의 중개를 의뢰할 계획이라면 새 전세 계약의 보증금을 기준으로 예상 중개보수를 계산해 보세요.', 'related': [['/blog/rent-tacit-renewal-tenant-notice-2026.html', '묵시적으로 갱신된 뒤 이사할 계획이라면 해지 통보 후 3개월을 어느 날부터 세는지 확인하세요.'], ['/blog/youth-butimok-jeonse-loan-renewal-2026.html', '청년 버팀목 전세대출을 이용 중이라면 계약 갱신에 맞춰 대출을 연장할 때 나이와 소득을 어떻게 심사하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국제운전면허증_유효기간_출국_발급비용_2026', 'slug': 'international-driving-permit-validity-fee-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/customs', 'ctaLabel': '해외직구 관세 예상액 계산하기', 'ctaHeading': '여행용품을 해외직구로 미리 주문한다면?', 'ctaDescription': '출국 전에 해외 쇼핑몰에서 주문해 국내로 배송받을 여행용품의 관세 예상액을 확인해 보세요. 국제운전면허증 발급 비용이나 귀국할 때 직접 가져오는 여행자 휴대품의 세금은 계산 대상에서 제외됩니다.', 'related': [['/blog/driver-license-birthday-renewal-2026.html', '국내 운전면허 적성검사 시기가 여행과 겹친다면 2026년 12월 31일까지 검사를 받을 수 있는 경우를 확인해 보세요.'], ['/blog/passport-fee-adult-child-pages-2026.html', '가족 여권을 함께 신청할 예정이라면 4인 가족이 26면과 58면 중 어느 쪽을 고르느냐에 따라 발급 비용이 얼마나 달라지는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_의료비_치아교정비_진단서_2026', 'slug': 'orthodontics-tax-credit-chewing-disorder-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 연말정산 계산기 열기', 'ctaHeading': '치아교정비를 반영하면 예상 세액은 얼마일까?', 'ctaDescription': '총급여와 공제 요건을 갖춘 의료비를 입력해 보세요. 다른 소득공제와 세액공제까지 반영한 연말정산 예상액을 확인할 수 있습니다.', 'related': [['/blog/medical-expense-tax-credit-3-percent.html', '실손보험금을 받았다면 어떤 금액을 빼고 총급여 3% 기준을 적용하는지 예시로 확인해 보세요.'], ['/blog/eyeglasses-tax-credit-2026.html', '자녀의 시력교정용 안경도 샀다면 구입비 50만 원 한도가 실제 세액공제액에 어떻게 반영되는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '근로계약서_미작성_미교부_서명_사본_2026', 'slug': 'employment-contract-signed-no-copy-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기로 예상 급여 확인하기', 'ctaHeading': '계약서에 적힌 시급으로 한 주에 얼마를 받을까?', 'ctaDescription': '계약서에서 시급과 근무일을 확인하고, 휴게시간을 뺀 근로시간을 기준으로 예상 급여를 계산해 보세요. 실제 근무시간과 수당 적용 여부에 따라 지급액이 달라질 수 있습니다.', 'related': [['/blog/night-work-break-pay-2026.html', '야간 근무 중 1시간을 쉰다면 휴게시간이 밤 10시 전후 어느 쪽에 걸리는지에 따라 야간수당이 어떻게 달라지는지 확인해 보세요.'], ['/blog/weekly-holiday-pay-final-week-resignation-2026.html', '마지막 출근일이 금요일이라면 퇴사하는 주의 주휴수당을 판단할 때 근로관계가 끝나는 날을 왜 확인해야 하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동차_명의이전_매매_증여_기한_2026', 'slug': 'vehicle-title-transfer-sale-vs-gift-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/acquisition', 'ctaLabel': '자동차 취득세 계산기 열기', 'ctaHeading': '자동차 명의이전 때 취득세는 얼마나 들까?', 'ctaDescription': '차량 조건을 입력해 취득세 예상액을 확인하세요. 증여세와 이전등록 신청 기한은 계산하지 않습니다.', 'related': [['/blog/mandatory-auto-insurance-gap-penalty-2026.html', '보험을 바꾸는 사이에 가입 공백이 생겼다면 운행하지 않은 기간의 의무보험 과태료 기준을 확인하세요.'], ['/blog/vehicle-tax-sale-refund.html', '차를 판 사람이 자동차세를 연납했다면 이전등록일에 따라 환급액이 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '요양원_비용_시설급여_식사재료비_2026', 'slug': 'nursing-home-bill-noncovered-meals-2026', 'category': 'other', 'categoryLabel': '복지·생활', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/insurance', 'ctaLabel': '4대보험 계산기로 장기요양보험료 추정하기', 'ctaHeading': '직장인 월급에서 장기요양보험료는 얼마나 빠질까?', 'ctaDescription': '4대보험 계산기에 월급을 입력해 급여에서 공제되는 장기요양보험료를 추정해 보세요. 요양원 입소비는 시설에서 받은 견적서의 급여비용과 비급여 내역으로 계산합니다.', 'related': [['/blog/long-term-care-grade-assessment-application-2026.html', '부모님의 장기요양등급을 처음 신청한다면 연령에 따라 준비할 서류와 방문조사 절차를 확인해 보세요.'], ['/blog/family-caregiver-home-care-2026.html', '집에서 가족이 직접 돌보는 방법도 고려하고 있다면 가족요양 급여로 인정되는 시간과 일수를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '출산전후휴가_급여_첫60일_2026', 'slug': 'maternity-leave-pay-first-60-days-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기 열기', 'ctaHeading': '휴가 전 평소 월급은 얼마였을까?', 'ctaDescription': '평소 월급의 예상 실수령액을 확인해 휴가 전후의 생활비를 비교하세요. 이 계산기로 출산전후휴가 급여를 계산할 수는 없습니다.', 'related': [['/blog/spouse-childbirth-leave-2026.html', '배우자와 함께 쉴 날짜를 정할 때 출산예정일 전부터 배우자 출산휴가를 쓰는 방법을 확인하세요.'], ['/blog/parental-leave-six-plus-six-sequential-2026.html', '부부가 육아휴직을 차례로 쓸 계획이라면 두 사람의 휴직 기간에 따라 6+6 적용 개월 수가 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '난임치료휴가_유급_4일_2026', 'slug': 'fertility-treatment-leave-paid-days-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-16', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기로 평소 월급 비교하기', 'ctaHeading': '평소 월급 실수령액은 얼마일까?', 'ctaDescription': '연봉 실수령액 계산기로 평소 월급을 추정해 급여명세서와 비교해 보세요. 난임치료휴가를 쓴 날의 실제 임금은 회사의 근태 기록과 급여 내역에서 확인하세요.', 'related': [['/blog/fertility-treatment-tax-credit-2026.html', '올해 난임시술비를 지출했다면 300만 원 예시로 연말정산 세액공제 계산 과정을 확인해 보세요.'], ['/blog/maternity-leave-pay-first-60-days-2026.html', '출산전후휴가를 계획하고 있다면 첫 60일의 급여를 회사와 고용보험이 어떻게 나누어 지급하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_수령나이_1964년생_1965년생_첫_지급월_2026', 'slug': 'national-pension-standard-age-first-month-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/pension-income.html', 'ctaLabel': '연금소득세 계산기 열기', 'ctaHeading': '연금으로 받는 돈에서 세금을 얼마나 낼까요?', 'ctaDescription': '공적연금을 선택하고 연간 수령액을 입력해 2026년 기준 세금을 참고하세요. 연금 지급월은 계산할 수 없습니다.', 'related': [['/blog/national-pension-continued-coverage-2026.html', '가입기간이 120개월에 못 미친다면 60세 이후에도 임의계속가입으로 부족한 기간을 채울 수 있는지 확인하세요.'], ['/blog/pension-early-claim-reduction-2026.html', '첫 연금까지 생활비가 부족하다면 2년 앞당겨 받을 때 월 연금액이 얼마나 줄어드는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'modified': '2027-01-02', 'relatedImageAlt': {'/blog/national-pension-continued-coverage-2026.html': '달력과 동전 그림 옆에 국민연금 10년 채우기라고 적은 이미지', '/blog/pension-early-claim-reduction-2026.html': '달력과 연금 수첩 옆에 조기노령연금 2년 먼저 받으면이라고 적은 이미지'}},
    {'file': '4시간_근무_휴게시간_30분_예외_2026', 'slug': 'four-hour-shift-break-opt-out-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기로 예상 일급 계산하기', 'ctaHeading': '내 시급으로 4시간 근무하면 일급은 얼마일까?', 'ctaDescription': '계약한 시급과 실제 근로시간을 입력해 예상 일급을 확인하세요. 휴게를 유급으로 정했거나 계약보다 오래 일한 날의 수당은 근로계약서와 급여명세서에서 별도로 확인하세요.', 'related': [['/blog/night-work-break-pay-2026.html', '야간 근무 중 한 시간을 쉬었다면 어느 시간대에 쉬었는지에 따라 야간수당이 얼마나 달라지는지 비교해 보세요.'], ['/blog/employment-contract-signed-no-copy-2026.html', '근로계약서에 서명하고 사본을 받지 못했다면 근무시간과 휴게 약정을 확인할 계약서를 어떻게 요청할지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '농지연금_가입조건_영농경력_5년_농지보유기간_2년_2026', 'slug': 'farmland-pension-farming-vs-ownership-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-income', 'ctaLabel': '공적연금 소득세 예상액 계산하기', 'ctaHeading': '국민연금에서 세금을 빼면 생활비로 얼마를 쓸 수 있을까요?', 'ctaDescription': '국민연금 등 공적연금의 예상 수령액으로 연금소득세와 지방소득세를 추정해 보세요. 실제 세액은 과세 대상 금액과 공제에 따라 달라집니다. 이 계산기로는 농지연금 월 지급액을 계산할 수 없습니다. 농지연금액은 입력하지 마세요.', 'related': [['/blog/national-pension-standard-age-first-month-2026.html', '농지연금과 국민연금을 함께 생활비로 쓰실 계획이라면 출생연도와 생일에 따라 국민연금을 몇 월분부터 받을 수 있는지 확인해 보세요.'], ['/blog/housing-pension-residence-exception-2026.html', '농지와 주택을 모두 소유하고 있다면 요양시설에 입소했거나 집에 세입자가 있을 때 주택연금의 실거주 요건을 어떻게 적용하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '건물_전세권_설정_존속기간_6개월_1년_2026', 'slug': 'building-jeonse-right-minimum-term-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/registration', 'ctaLabel': '전세권 설정 등록면허세 계산하기', 'ctaHeading': '전세권 설정에 드는 등록면허세는 얼마일까?', 'ctaDescription': '등록면허세 계산기에서 ‘전세권 설정’을 선택해 예상 세액을 확인하세요. 전세권 존속기간과 등기 총비용은 계산하지 않습니다.', 'related': [['/blog/move-in-fixed-date-lease-priority.html', '주택 임차인으로서 보증금을 보호받으려면 전입신고와 확정일자가 각각 어떤 역할을 하는지 확인해 보세요.'], ['/blog/rent-tacit-renewal-tenant-notice-2026.html', '주택 임대차가 묵시적으로 갱신됐다면 임차인의 해지 통지 후 3개월을 어느 날부터 세는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '중도상환수수료_3년_상환시점_이자_비교_2026', 'slug': 'loan-prepayment-fee-three-year-rule-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 월 상환액 계산하기', 'ctaHeading': '일부 상환 후 매달 얼마씩 갚게 될까요?', 'ctaDescription': '상환 후 남을 원금과 금리, 남은 대출 기간을 입력해 상환 방식별 월 납입액을 추정해 보세요. 실제 납입 일정은 은행에서 확인하세요. 대출금 계산기로는 중도상환수수료를 계산할 수 없습니다.', 'related': [['/blog/mortgage-fixed-rate-prepayment-fee-2026.html', '보금자리론을 이용 중이라면 원금 2,000만 원을 미리 갚는 예시로 상품별 수수료 계산법과 면제 조건을 확인해 보세요.'], ['/blog/loan-withdrawal.html', '신용대출을 받은 지 일주일이라면 대출계약을 철회할 때와 중도상환할 때 각각 어떤 비용을 내는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '수습기간_급여_6개월_1년_최저임금_2026', 'slug': 'probation-minimum-wage-six-month-contract-2026', 'category': 'income', 'categoryLabel': '소득', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기로 예상 급여 비교하기', 'ctaHeading': '시급에 따라 예상 급여는 얼마나 달라질까?', 'ctaDescription': '같은 근무시간에 계약 시급과 실제 적용한 시급을 각각 입력해 예상 급여를 비교하세요. 계산 결과는 참고용이며 수습 감액 요건이나 약정의 효력을 판정하지 않습니다.', 'related': [['/blog/employment-contract-signed-no-copy-2026.html', '서명한 계약서가 없어 수습 시급을 확인하기 어렵다면 근로계약서 교부 의무와 사본을 요청하는 방법을 살펴보세요.'], ['/blog/minimum-wage-monthly-pay-2027.html', '계약기간이 해를 넘긴다면 2027년 근무분에 적용할 최저시급과 주 40시간 기준 월 환산액을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직금_지급기한_14일_월급날_연장합의_2026', 'slug': 'severance-payment-fourteen-day-agreement-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/severance.html', 'ctaLabel': '퇴직금 예상액 계산하기', 'ctaHeading': '회사에서 정산한 퇴직금은 예상액과 얼마나 다를까요?', 'ctaDescription': '입사일과 퇴사일, 최근 3개월의 세전 급여를 입력해 퇴직금 예상액을 확인하세요. 지급기한과 지연이자는 계산기에 포함되지 않습니다.', 'related': [['/blog/severance-calculator-last-working-day-2026.html', '마지막 출근 뒤 연차를 썼다면 퇴직금 계산기에 어떤 날짜를 넣어야 하는지 확인하세요.'], ['/blog/severance-irp-payment-exceptions-2026.html', '월급 통장에 퇴직금이 들어오지 않았다면 IRP 계좌로 받는 경우와 일반 통장으로 받을 수 있는 경우를 비교해 보세요.'], ['/blog/unpaid-severance-limitation-three-years-2026.html', '퇴직금을 오래 받지 못했다면 3년의 소멸시효를 언제부터 세는지 지급기한과 구분해 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'normalizeRelatedAmounts': True, 'modified': '2027-01-01', 'relatedImageAlt': {'/blog/severance-calculator-last-working-day-2026.html': '짙은 청록색 바탕에 ‘퇴직금 계산기’와 ‘퇴직일 입력’이 적혀 있고 작은 계산기 옆 탁상달력이 12월 31일에서 1월 1일로 넘어가는 그림', '/blog/severance-irp-payment-exceptions-2026.html': '통장과 지폐, 동전 옆에 퇴직금 IRP 300만 원 기준이라고 적은 이미지', '/blog/unpaid-severance-limitation-three-years-2026.html': '왼쪽에 ‘퇴직금 시효’, ‘3년 + 14일?’ 문구가 있고 오른쪽에 서류 상자와 달력이 놓인 그림'}},
    {'file': '지방세_환급금_조회_5년_소멸시효_2026', 'slug': 'wetax-local-tax-refund-expiry-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/vehicle-tax', 'ctaLabel': '연간 자동차세 예상액 계산하기', 'ctaHeading': '내 차의 연간 자동차세는 얼마일까?', 'ctaDescription': '자동차세 납부 내역과 비교할 연간 예상 세액을 계산해 보세요. 실제 환급액과 청구권의 소멸시효는 해당 지자체에 확인해야 합니다.', 'related': [['/blog/national-tax-refund-lookup-2026.html', '소득세처럼 국가에 낸 세금도 돌려받을 게 있다면 홈택스에서 미수령 국세환급금을 조회하고 신청하는 절차를 확인하세요.'], ['/blog/vehicle-tax-sale-refund.html', '자동차세를 연납한 뒤 차를 팔았다면 이전등록일과 납부 승계 여부에 따라 환급액이 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '배우자_유산휴가_청구기한_유급_일수_2026', 'slug': 'spouse-pregnancy-loss-leave-claim-period-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산하기', 'ctaHeading': '평소 월급의 세후 예상액은 얼마일까요?', 'ctaDescription': '연봉을 입력하면 평소 월급에서 세금과 사회보험료를 뺀 예상액을 확인할 수 있습니다. 휴가 기간의 임금이나 고용보험 휴가급여는 계산하지 않습니다.', 'related': [['/blog/spouse-childbirth-leave-2026.html', '배우자 출산전후휴가는 언제부터 쓸 수 있는지 출산예정일을 기준으로 살펴보세요. 유산·사산휴가와는 별개 제도입니다.'], ['/blog/family-care-leave-combined-day-limit-2026.html', '가족돌봄휴직을 따로 검토한다면 가족돌봄휴가로 사용한 날이 연간 휴직 한도에 어떻게 반영되는지 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '도시가스_요금감면_신청일_한도_2026', 'slug': 'city-gas-discount-midmonth-proration-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/rent-credit', 'ctaLabel': '월세 세액공제 계산하기', 'ctaHeading': '월세 세액공제 예상액도 따로 확인해 보세요', 'ctaDescription': '월세와 가스비를 함께 송금했다면 계약서에서 월세 금액을 확인하세요. 가스비를 제외한 월세로 세액공제 예상액을 계산해 볼 수 있습니다.', 'related': [['/blog/city-gas-cashback-2026.html', '지난겨울보다 가스 사용량을 줄였다면 절약한 만큼 도시가스 캐시백을 얼마나 받을 수 있는지 살펴보세요.'], ['/blog/energy-voucher-2026.html', '겨울 난방비에 에너지바우처를 쓰려는 가구라면 신청 대상과 요금에서 차감되는 금액을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전기요금_복지할인_중증장애인_겨울_한도_2026', 'slug': 'electricity-severe-disability-winter-cap-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '월급 실수령액 계산하기', 'ctaHeading': '이번 달 생활비를 짤 때 쓸 수 있는 월급은 얼마일까요?', 'ctaDescription': '연봉을 입력해 세금과 사회보험료를 뺀 월급 실수령액을 예상해 보세요. 전기요금은 고지서에 나온 실제 납부액을 가계 지출에 따로 반영하면 됩니다.', 'related': [['/blog/kepco-energy-cashback-december-2026.html', '전기 사용량을 줄였다면 한전 에너지캐시백을 받을 수 있는지 12월 검침분 예시로 계산해 보세요.'], ['/blog/energy-voucher-2026.html', '겨울 난방비 지원도 필요하다면 에너지바우처 신청 대상과 난방비 차감액을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '기초연금_부부감액_수급권자_각자_20퍼센트_2026', 'slug': 'basic-pension-couple-reduction-both-eligible-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/pension-income', 'ctaLabel': '월 연금소득세 예상액 계산하기', 'ctaHeading': '국민연금과 사적연금의 월 소득세도 따로 살펴보세요', 'ctaDescription': '국민연금과 사적연금에 대한 월 연금소득세를 예상하는 계산기입니다. 기초연금 감액은 계산하지 않습니다.', 'related': [['/blog/basic-pension-car-value-2026.html', '부부가 보유한 자동차의 차량가액과 차령이 기초연금 심사에 어떻게 반영되는지 살펴보세요.'], ['/blog/basic-pension-mobile-bill-discount-2026.html', '기초연금을 받기 시작했다면 휴대폰 요금에 따라 통신비를 얼마나 감면받을 수 있는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상가_권리금_회수기회_보호기간_만료_6개월_2026', 'slug': 'shop-goodwill-recovery-six-month-window-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '상가 임대차 중개보수 상한 계산하기', 'ctaHeading': '상가 임대차계약의 중개보수 상한은 얼마일까요?', 'ctaDescription': '부동산 유형에서 상가에 해당하는 항목을 고르고 새 임대차의 보증금과 월세를 입력해 중개보수 상한을 추정해 보세요. 권리금과 손해배상액은 이 계산에 포함되지 않습니다.', 'related': [['/blog/commercial-lease-renewal-ten-years-2026.html', '같은 점포에서 영업을 이어갈 계획이라면 계약갱신을 요구할 수 있는 10년의 계산법과 통지 기한을 확인해 보세요.'], ['/blog/business-closure-vat-deadline-2026.html', '가게를 넘기고 폐업한다면 폐업일을 기준으로 마지막 부가세 신고 기한을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '장애인_고속도로_통행료_할인_선불_후불_2026', 'slug': 'disability-highpass-prepaid-discount-timing-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/vehicle-tax', 'ctaLabel': '자동차세 일반 세액 계산하기', 'ctaHeading': '차량 유지비 중 자동차세는 얼마일까요?', 'ctaDescription': '차종과 배기량 등에 따른 일반 자동차세 예상액을 계산합니다. 통행료 할인액이나 장애인 자동차세 감면 대상 여부는 확인할 수 없습니다.', 'related': [['/blog/unpaid-highway-toll-surcharge-2026.html', '선불 잔액이 부족해 통행료를 내지 못했다면 미납액에 부가통행료가 붙는 조건을 확인하세요.'], ['/blog/disabled-vehicle-tax-exemption-2026.html', '통행료 할인을 받는 차량의 자동차세도 궁금하다면 1,998cc 승용차 사례로 면제 요건과 세액을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전세금_내용증명_반송_갱신거절_도달_증빙_2026', 'slug': 'jeonse-notice-delivery-proof-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-17', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '새 전셋집 중개보수 상한 계산하기', 'ctaHeading': '이사할 집의 중개보수는 얼마일까요?', 'ctaDescription': '새로 구할 집의 전세보증금을 입력해 중개보수 상한을 추정해 보세요. 실제 중개보수는 상한 안에서 중개사와 협의해 정합니다.', 'related': [['/blog/rent-tacit-renewal-tenant-notice-2026.html', '이미 계약이 묵시적으로 갱신됐다면 해지 통지 후 3개월을 어느 날부터 세는지 확인해 보세요.'], ['/blog/leasehold-registration-order-2026.html', '계약이 끝나도 보증금을 돌려받지 못해 임차권등기명령을 고려한다면 신청에 드는 비용을 항목별로 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국세_납세증명서_발급_유효기간_30일_2026', 'slug': 'national-tax-certificate-short-validity-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 상환액 계산하기', 'ctaHeading': '대출을 받으면 매달 얼마를 갚을까요?', 'ctaDescription': '대출금액과 금리, 기간을 입력하고 원리금균등·원금균등·만기일시 상환 방식에 따라 월별 예상 상환액과 총이자가 어떻게 달라지는지 비교해 보세요.', 'related': [['/blog/income-certificate-receipts-vs-income-2026.html', '은행에 소득금액증명도 제출한다면 총급여와 소득금액이 다르게 표시되는 이유를 계산 예시로 확인해 보세요.'], ['/blog/business-registration-reissue-or-certificate-2026.html', '사업자 서류도 준비한다면 사업자등록증을 다시 발급받을 때와 사업자등록증명을 신청할 때를 구분해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '증여세_면제한도_부모_조부모_공제잔액_2026', 'slug': 'gift-deduction-grandparent-parent-shared-limit-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기로 예상 세액 확인하기', 'ctaHeading': '이번 증여에 합산할 금액은 얼마인가요?', 'ctaDescription': '증여자와의 관계를 선택하고 이번 증여액을 입력하세요. 10년 내 동일인 기증여액에는 합산 대상만 입력하세요. 다른 직계존속에게서 이미 공제받은 금액은 계산기에 반영되지 않습니다.', 'related': [['/blog/repeat-gift-prior-tax-credit-2026.html', '부모님께 처음 증여받을 때 세금을 냈다면 두 번째 신고에서 그 세금을 얼마나 공제할 수 있는지 확인하세요.'], ['/blog/gift-skip-generation-surcharge-base-2026.html', '조부모가 손주에게 1억 원을 줄 때 세대생략 할증액이 150만 원인 이유를 확인하세요.'], ['/blog/cash-gift-tax-filing-deadline-2026.html', '12월에 현금을 받았다면 다음 해 신고·납부 기한과 준비할 자료를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/repeat-gift-prior-tax-credit-2026.html': '‘증여세 합산 먼저 낸 세금’ 문구 옆에 놓인 선물 상자와 확인 표시가 있는 영수증, 금화', '/blog/gift-skip-generation-surcharge-base-2026.html': '짙은 청록색 배경에 ‘손주 증여 할증 30%’ 문구와 선물 상자, 계산기가 있는 그림', '/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림'}, 'modified': '2026-12-31', 'normalizeRelatedAmounts': True},
    {'file': '장애수당_보장시설_6만원_3만원_지급기준_2026', 'slug': 'disability-allowance-residential-facility-rates-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산하기', 'ctaHeading': '월급에서 생활비로 쓸 수 있는 돈은 얼마일까요?', 'ctaDescription': '근로소득이 있는 가구라면 세금과 보험료를 뺀 예상 월 실수령액을 확인해 생활비 예산을 세워 보세요. 이 계산기로는 장애수당 수급액이나 가구의 소득인정액을 계산할 수 없습니다.', 'related': [['/blog/disability-pension-age-65-transition-2026.html', '장애인연금을 받는 가족이 만 65세를 앞두고 있다면 기초연금을 언제 따로 신청해야 하는지 확인해 보세요.'], ['/blog/disabled-assistance-copayment-2026.html', '장애인 활동지원 서비스를 이용한다면 소득에 따라 매달 부담할 비용이 어떻게 달라지고 누가 면제되는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_경로우대_근로자_본인_추가공제_2026', 'slug': 'year-end-senior-deduction-employee-self-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 예상액 계산하기', 'ctaHeading': '총급여에 따른 근로소득세는 얼마일까요?', 'ctaDescription': '계산기에는 본인 기본공제가 이미 반영되므로 부양가족 수에 본인을 더하지 마세요. 경로우대 공제는 별도 입력란이 없어 예상 세액은 참고용입니다. 실제 공제 내역은 회사 정산 결과에서 확인하세요.', 'related': [['/blog/parent-dependent-deduction-pension.html', '국민연금을 받는 부모님을 공제 대상으로 올릴 때 연금 수령액에서 소득금액을 계산하는 과정을 확인해 보세요.'], ['/blog/year-end-tax-disability-deduction-2026.html', '장애인 추가공제 대상과 병원에서 발급받는 장애인증명서의 요건을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/parent-dependent-deduction-pension.html': '녹색 연말정산 책과 국민연금 지급내역서 위의 빨간 돋보기 옆에 부모님 인적공제의 소득·나이 기준과 150만 원 소득공제를 안내하는 그림'}},
    {'file': '생리휴가_무급_월급계산_월1일_이월기준_2026', 'slug': 'menstrual-leave-pay-and-monthly-use-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉으로 월 실수령액 계산하기', 'ctaHeading': '내 연봉으로 매달 얼마를 받을까요?', 'ctaDescription': '연봉을 입력하면 세금과 4대 보험료를 뺀 예상 월 실수령액을 확인할 수 있습니다. 평소 월급을 가늠하는 참고용으로 활용하세요. 생리휴가를 쓴 달에 회사가 실제로 반영한 금액은 급여명세서에서 확인할 수 있습니다.', 'related': [['/blog/annual-leave-monthly-accrual-under-one-year-2026.html', '입사 첫해에 한 달씩 일하면서 연차가 언제 생기고 1년을 채우면 휴가 일수가 어떻게 달라지는지 확인해 보세요.'], ['/blog/unused-annual-leave-promotion-pay-2026.html', '연차 사용을 권하는 회사의 안내를 받았다면 어떤 절차를 거쳐야 미사용 연차수당 지급 의무가 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연장근로수당_주33시간_하루9시간_계산_2026', 'slug': 'overtime-daily-eight-below-weekly-forty-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급으로 기본급 계산하기', 'ctaHeading': '평소 근무 일정에 따른 기본급은 얼마일까요?', 'ctaDescription': '매일 같은 시간씩 근무하는 경우의 기본급을 가늠하는 참고용입니다. 연차와 연장근로가 섞인 주에는 날짜별로 실근로시간을 확인하고 연장근로 가산액을 별도로 계산하세요.', 'related': [['/blog/night-work-break-pay-2026.html', '근무가 밤 10시를 넘겼다면 야간 시간대에 쉬었던 1시간을 빼고 야간수당을 계산하는 방법을 확인하세요.'], ['/blog/holiday-work-over-eight-hours-pay-2026.html', '공휴일에 10시간을 일한 경우에는 8시간까지와 그 이후의 휴일근로 가산율이 어떻게 다른지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '장제급여_80만원_신청인_장례증빙_2026', 'slug': 'funeral-benefit-actual-organizer-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '예상 상속세 계산하기', 'ctaHeading': '상속세도 확인하려는 유족께', 'ctaDescription': '상속재산과 공제 항목을 입력하면 예상 상속세를 계산할 수 있습니다. 상속세 계산기로는 장제급여 신청 자격이나 지급 여부를 판정할 수 없습니다.', 'related': [['/blog/inheritance-funeral-expense-deduction-2026.html', '상속세 신고를 준비한다면 장례식장 비용과 봉안시설 비용에 각각 어떤 공제 한도가 적용되는지 확인해 보세요.'], ['/blog/inherited-account-autopay-restrictions-2026.html', '고인의 계좌에서 공과금 등이 빠져나가고 있다면 상속인 금융거래 조회 후 자동이체가 언제 제한될 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '과태료_이의신청_부과통지_60일_2026', 'slug': 'fine-objection-notice-vs-final-order-2026', 'category': 'fines', 'categoryLabel': '과태료', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#fines/parking', 'ctaLabel': '주정차 위반 과태료 예상액 계산하기', 'ctaHeading': '주정차 위반 과태료는 얼마일까?', 'ctaDescription': '차종과 위반 구역에 따른 금액을 비교하는 참고용입니다. 의견 제출 기한과 이의제기 기간은 통지서와 송달 기록을 확인하세요.', 'related': [['/blog/disabled-parking-obstruction-fines-2026.html', '장애인전용주차구역에서 주차 위반과 주차방해를 구분하는 기준을 보면 통지서에 적힌 금액이 왜 다른지 알 수 있습니다.'], ['/blog/mandatory-auto-insurance-gap-penalty-2026.html', '자동차를 세워 둔 기간에 의무보험이 만료됐다면 미가입 일수에 따라 과태료가 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '해산급여_주거급여_쌍둥이_출산_140만원_2026', 'slug': 'basic-livelihood-childbirth-twins-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산하기', 'ctaHeading': '출산 전후 생활비로 쓸 수 있는 월급은 얼마일까요?', 'ctaDescription': '월급을 받는 가정이라면 연봉에서 세금과 4대 보험료를 뺀 월 예상 실수령액을 출산 전후 가계예산에 참고하세요. 이 계산기는 소득인정액을 산정하거나 해산급여 수급 자격을 판정하지 않습니다.', 'related': [['/blog/multiple-pregnancy-medical-voucher-extra-payment-2026.html', '다태아를 임신했다면 임신·출산 진료비 지원액이 태아 수에 따라 어떻게 달라지고 언제 추가 신청이 필요한지 확인해 보세요.'], ['/blog/diaper-voucher-sixty-day-application-2026.html', '기저귀 바우처를 준비한다면 출생 후 60일을 기준으로 신청 시기에 따라 몇 달분을 받을 수 있는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '취득세_납부기한_아파트_등기접수일_2026', 'slug': 'home-acquisition-tax-before-registration-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/acquisition', 'ctaLabel': '주택 취득세 예상액 계산하기', 'ctaHeading': '아파트 매매로 낼 취득세는 얼마일까?', 'ctaDescription': '취득세 계산기는 매매가와 주택 보유 조건에 따른 세액 참고용입니다. 신고·납부 기한은 취득일과 등기 신청서 접수일을 기준으로 확인하세요.', 'related': [['/blog/temporary-two-home-acquisition-tax-disposal-deadline-2026.html', '기존 집을 보유한 채 이사한다면 새집 취득세 신고 후 종전 주택을 언제까지 처분해야 하는지 살펴보세요.'], ['/blog/inherited-home-acquisition-tax-2026.html', '상속으로 집을 취득했다면 매매와 달라지는 신고기한과 시가표준액에 따른 세액 계산 예시를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전입신고_과태료_14일_지연기준_2026', 'slug': 'moving-in-registration-late-penalty-2026', 'category': 'fines', 'categoryLabel': '과태료', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '부동산 중개수수료 계산하기', 'ctaHeading': '이사 비용 중 중개수수료는 얼마일까요?', 'ctaDescription': '이번 이사에 든 비용을 정리할 때 거래 유형과 계약 금액을 입력해 중개수수료를 계산해 보세요. 전입신고 과태료는 위 표에서 지연 기간별 기준액을 확인할 수 있습니다.', 'related': [['/blog/move-in-fixed-date-lease-priority.html', '전세 보증금이 걱정된다면 전입신고와 확정일자가 각각 어떤 역할을 하는지, 대항력은 언제 생기는지 살펴보세요.'], ['/blog/late-lease-report-penalty-2026.html', '임대차계약 신고도 늦었다면 전월세 신고제의 신고기한과 과태료 기준을 따로 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동차_취득세_다자녀_6인승_7인승_2026', 'slug': 'two-child-car-tax-six-vs-seven-seats-2026', 'category': 'vehicle', 'categoryLabel': '자동차 세금', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#vehicle/acquisition', 'ctaLabel': '일반 승용차 취득세 예상액 계산하기', 'ctaHeading': '승용차 취득세가 감면 전에 얼마일까요?', 'ctaDescription': '일반 승용차의 감면 전 취득세를 가늠할 때만 참고하세요. 두 자녀 감면액은 승차 정원과 산출세액을 기준으로 별도로 계산합니다.', 'related': [['/blog/vehicle-bond-refund.html', '차를 등록할 때 매입한 자동차채권이 있다면 만기 후 환급금을 어디에서 조회할 수 있는지 확인하세요.'], ['/blog/vehicle-title-transfer-sale-vs-gift-2026.html', '기존 차를 팔거나 가족에게 증여한다면 매매와 증여에 따라 달라지는 이전등록 기한도 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '부동산_실거래_신고_매매해제_30일_2026', 'slug': 'cancelled-home-sale-report-deadline-2026', 'category': 'real-estate', 'categoryLabel': '부동산 세금', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '중개수수료 상한 계산하기', 'ctaHeading': '다음 집을 계약할 때 중개수수료는 얼마일까요?', 'ctaDescription': '새로 알아보는 주택의 매매 예정 금액을 입력해 중개수수료 상한을 확인해 보세요. 이번에 해제한 계약의 중개보수 지급 여부는 별도로 확인해야 합니다.', 'related': [['/blog/real-estate-double-deposit-compensation-tax.html', '매도인이 계약금의 두 배를 돌려줬다면 원금과 배상금 중 어떤 금액에 세금이 붙는지 확인해 보세요.'], ['/blog/fine-objection-notice-vs-final-order-2026.html', '과태료 통지서를 받았다면 사전통지와 부과고지 중 어느 단계인지에 따라 의견 제출과 이의제기 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '신용카드_분실신고_부정사용_60일_2026', 'slug': 'lost-credit-card-unauthorized-charge-lookback-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '월급 실수령액 계산하기', 'ctaHeading': '카드 결제일 전 이번 달 지출 점검', 'ctaDescription': '결제일 전에 분쟁 중인 금액이 이번 달에 어떻게 청구되는지 카드사에 먼저 확인하세요. 월급 실수령액 예상치는 본인이 사용한 카드 대금과 생활비 예산을 점검할 때만 참고하세요. 부정사용 보상액은 계산하지 않습니다.', 'related': [['/blog/credit-card-installment-payment-dispute-2026.html', '직접 할부로 결제한 뒤 가게가 폐업했다면 남은 할부금에 대해 항변권을 행사할 수 있는 요건을 살펴보세요.'], ['/blog/mistaken-transfer-recovery-2026.html', '계좌번호를 잘못 입력해 다른 사람에게 돈을 보냈다면 착오송금 반환지원을 신청하는 절차를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '월세_인상률_증액청구_1년_2026', 'slug': 'residential-rent-raise-one-year-rule-2026', 'category': 'real-estate', 'categoryLabel': '부동산 세금', 'date': '2026-12-18', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/rent-credit', 'ctaLabel': '월세 세액공제 계산기', 'ctaHeading': '올해 실제로 낸 월세로 세액공제액을 알아볼까요?', 'ctaDescription': '월세가 바뀌었다면 올해 실제로 낸 월세 합계를 납입 개월 수로 나눠 보세요. 이 월평균액과 납입 개월 수를 입력하고, 결과에 표시된 연간 월세 합계가 실제 납부액과 맞는지 확인해 세액공제 예상액을 가늠하세요.', 'related': [['/blog/home-lease-renewal-request-window-2026.html', '계약 만료가 다가온다면 주택 계약갱신청구권을 언제부터 언제까지 행사할 수 있는지 확인해 보세요.'], ['/blog/jeonse-monthly-rent-conversion-rate-2026.html', '집주인이 보증금을 낮추는 대신 월세를 올리자고 했다면 전월세 전환율로 줄어든 보증금에 해당하는 월세를 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국민연금_임의가입_전업주부_첫보험료_2026', 'slug': 'voluntary-pension-homemaker-before-sixty-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/insurance', 'ctaLabel': '직장인 4대보험료 계산하기', 'ctaHeading': '재취업하면 월급에서 4대보험료가 얼마나 빠질까요?', 'ctaDescription': '재취업을 앞두고 있다면 예상 급여를 입력해 직장인 본인이 부담할 국민연금과 다른 사회보험료를 비교해 보세요. 이 계산기는 직장인용으로 임의가입 보험료 계산에는 쓰지 않습니다.', 'related': [['/blog/national-pension-continued-coverage-2026.html', '만 60세까지 가입기간 10년을 채우기 어렵다면 임의계속가입을 신청할 수 있는 조건을 확인해 보세요.'], ['/blog/national-pension-contribution-rate-2027.html', '2027년에 다시 일할 계획이라면 직장에 다닐 때와 지역가입자로 일할 때 본인이 부담하는 보험료를 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '실업급여_부정수급_하루_알바_신고시점_2026', 'slug': 'unemployment-benefit-one-day-work-report-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급으로 하루 임금 계산하기', 'ctaHeading': '하루 일한 대가는 얼마로 약정했나요?', 'ctaDescription': '약정 시급과 실제 근무시간을 기준으로 하루치 임금을 가늠해 보세요. 시급 계산기로는 실업인정일수나 구직급여 지급액을 산정할 수 없습니다.', 'related': [['/blog/unemployment-recognition-job-activity-evidence-2026.html', '이번 회차에 제출할 입사 지원 기록과 온라인 취업특강 수강 내역이 구직활동으로 인정되는지 확인해 보세요.'], ['/blog/unemployment-sickness-benefit-claim-2026.html', '실업급여 수급 중 질병으로 구직활동을 할 수 없었다면 상병급여의 청구 시기와 지급일수 계산법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '유산휴가_임신기간_105일_106일_시작일_2026', 'slug': 'miscarriage-leave-week-15-16-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산하기', 'ctaHeading': '평소 세후 월급과 비교하려면', 'ctaDescription': '연봉을 입력해 평소 한 달 실수령액을 추정해 보세요. 이 계산기로는 유산·사산휴가 급여나 휴가 시작일과 종료일을 계산할 수 없습니다.', 'related': [['/blog/spouse-pregnancy-loss-leave-claim-period-2026.html', '배우자도 휴가를 신청할 예정이라면 회사에 언제까지 청구할 수 있고 며칠이 유급인지 확인해 보세요.'], ['/blog/maternity-leave-pay-first-60-days-2026.html', '출산전후휴가의 경우 첫 60일 동안 회사와 고용보험이 급여를 어떻게 나누어 지급하는지 살펴볼 수 있습니다.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '한정승인_신문공고_5일_채권신고_2개월_2026', 'slug': 'limited-acceptance-creditor-public-notice-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '상속세 예상액 계산하기', 'ctaHeading': '상속재산에 대한 예상 세액은 얼마일까?', 'ctaDescription': '상속재산과 공제 내역을 입력해 예상 상속세를 가늠해 보세요. 계산 결과는 세액 참고용이며 공고 기한이나 채권자별 변제액은 산정하지 않습니다.', 'related': [['/blog/inheritance-renunciation-limited-acceptance-period-2026.html', '가정법원에 상속포기나 한정승인을 신고할 때 3개월을 어느 날부터 세는지 사례로 확인할 수 있습니다.'], ['/blog/inheritance-asset-lookup-deadline-2026.html', '고인의 재산과 금융채무를 더 확인하려면 안심상속 원스톱 서비스의 신청 기한과 조회 항목을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '간이과세자_세금계산서_신규_영수증_발급기간_2026', 'slug': 'simplified-vat-first-period-tax-invoice-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/vat', 'ctaLabel': '부가가치세 계산하기', 'ctaHeading': '문구점의 예상 부가세는 얼마일까요?', 'ctaDescription': '부가가치세 계산기에서 간이과세자와 업종을 선택하고 매출과 매입 금액을 입력해 예상 세액을 살펴보세요. 계산기는 세금계산서 발급 자격이나 영수증 발급 의무기간을 판정하지 않습니다.', 'related': [['/blog/simplified-vat-payment-exemption-threshold-2026.html', '개업 첫해 매출을 환산해 부가세 납부면제 여부를 판단하는 방법과 신고 의무를 확인할 수 있습니다.'], ['/blog/cash-receipt-mandatory-issuance-2026.html', '현금으로 대금을 받았다면 현금영수증 의무발행 업종과 거래 금액 기준, 무기명 발급 기한을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '긴급복지_의료지원_간병비_300만원_2026', 'slug': 'emergency-medical-support-before-discharge-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산하기', 'ctaHeading': '입원비를 낸 뒤 한 달 생활비는 얼마나 남을까?', 'ctaDescription': '예상 월 실수령액에서 직접 부담할 의료비와 고정 지출을 빼 생활비를 가늠해 보세요. 계산 결과로 긴급복지 대상 여부나 지원액을 판단할 수 없습니다.', 'related': [['/blog/catastrophic-medical-expense-support-2026.html', '실손보험금을 받았다면 재난적의료비 지원액을 계산할 때 어떤 비용을 빼는지 확인할 수 있습니다.'], ['/blog/emergency-welfare-job-loss-conditions-2026.html', '배우자 실직으로 생활비도 부족해졌다면 긴급복지 생계지원의 실직 요건과 가구 소득 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '임금명세서_기재사항_시급제_계산방법_공제내역_2026', 'slug': 'variable-pay-wage-statement-calculation-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급으로 월급 계산하기', 'ctaHeading': '지금 시급으로 한 달에 얼마나 받을까요?', 'ctaDescription': '시급과 하루 근무시간, 주당 근무일수를 입력해 월급을 추정해 보세요. 매주 같은 일정으로 일한다고 보고 월 단위로 환산하므로 실제 교대 일정과 급여 마감일에 따라 명세서 금액과 차이가 날 수 있습니다.', 'related': [['/blog/overtime-daily-eight-below-weekly-forty-2026.html', '한 주에 33시간 일하고 하루는 9시간 근무한 사례로 연장근로수당이 붙는 시간과 금액을 확인해 보세요.'], ['/blog/salary-take-home.html', '급여에서 빠져나간 보험료와 소득세를 나눠 보고 연봉에서 월 실수령액을 계산하는 과정을 살펴볼 수 있습니다.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '보험_실효_해지일_해약환급금_부활_2026', 'slug': 'lapsed-insurance-reinstatement-refund-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉으로 월 실수령액 계산하기', 'ctaHeading': '다음 달 보험료를 내고 얼마나 남을까?', 'ctaDescription': '다음 달 보험료 예산을 짤 때 예상 월 실수령액에서 고정비와 보험료를 빼 보세요. 부활에 필요한 금액은 보험사에 확인하세요.', 'related': [['/blog/insurance-policy-loan-interest-2026.html', '해약환급금에서 차감된 대출 원금과 이자를 대조할 때 대출 기간에 따른 이자 계산 예시를 참고하세요.'], ['/blog/unclaimed-insurance-maturity-interest-2026.html', '다른 계약에서 아직 받지 않은 만기보험금이 있다면 어디서 찾고 만기 이후 이자는 어떻게 계산하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '부가세_조기환급_기계_신고기한_15일_2026', 'slug': 'early-vat-refund-equipment-deadline-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/vat', 'ctaLabel': '부가세 환급액 계산하기', 'ctaHeading': '두 달 매출과 매입을 합치면 부가세 환급액은 얼마일까요?', 'ctaDescription': '부가세 계산기에서 일반과세자를 선택하고 공급가액 기준으로 매출 500만 원, 공제 가능한 매입 1,200만 원을 입력해 보세요. 기계 1,000만 원과 판매용 재고 200만 원을 합친 예시의 예상 환급액은 70만 원입니다. 조기환급 요건과 신고기한은 별도로 확인하세요.', 'related': [['/blog/vat-refund-output-input-tax.html', '매입세액 중 공제받을 수 있는 금액을 가려내고 매출세액과 비교해 환급액을 계산하는 과정을 살펴보세요.'], ['/blog/vat-business-card-registration-before-2026.html', '사업용 신용카드를 등록하기 전에 결제한 물품이 있다면 매입세액 공제에 필요한 증빙을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '수정세금계산서_반품_환입_작성일자_2026', 'slug': 'corrected-tax-invoice-return-vs-cancellation-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/vat', 'ctaLabel': '반품분 부가세 계산하기', 'ctaHeading': '반품액 33만 원에 포함된 부가세는 얼마일까요?', 'ctaDescription': '부가세 계산기에서 일반과세자를 선택하고 매출에 부가세를 뺀 공급가액 30만 원을 양수로 입력하세요. 매출세액이 3만 원인지 확인하면 반품으로 줄어드는 세액의 크기를 점검할 수 있습니다.', 'related': [['/blog/vat-bad-debt-tax-credit-confirmed-date-2026.html', '거래처가 상품을 가져간 뒤 외상대금을 지급하지 않았다면 대손세액공제를 받을 수 있는 요건과 시기를 확인해 보세요.'], ['/blog/simplified-vat-first-period-tax-invoice-2026.html', '간이과세자로 사업을 시작했다면 첫 세금계산서를 언제부터 발급할 수 있는지 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '보상휴가제_평일_연장근로_2시간_전환_2026', 'slug': 'compensatory-leave-overtime-conversion-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '평소 근무 일정으로 기본급을 추정해 보세요', 'ctaDescription': '시급 계산기에 평소 시급과 매주 고정된 근무 일정을 입력해 기본급을 추정할 때 참고하세요. 법정 통상임금과 보상휴가 시간은 이 계산기에서 자동으로 산정하지 않습니다.', 'related': [['/blog/overtime-daily-eight-below-weekly-forty-2026.html', '한 주에 40시간을 채우지 않아도 하루 9시간 일한 날에 연장근로수당이 생기는지 확인해 보세요.'], ['/blog/variable-pay-wage-statement-calculation-2026.html', '연장근로에 대해 이미 받은 금액을 찾을 때 임금명세서에서 어떤 항목과 계산식을 살펴봐야 하는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '월세_연체_주택_2기분_일부입금_해지기준_2026', 'slug': 'residential-rent-arrears-two-periods-2026', 'category': 'real-estate', 'categoryLabel': '부동산 세금', 'date': '2026-12-19', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '부동산 중개수수료 계산기 열기', 'ctaHeading': '이사 예산에 중개수수료를 반영해 보세요', 'ctaDescription': '이사를 계획하고 있다면 새로 계약할 주택의 보증금과 월세를 입력해 중개수수료 상한을 확인해 보세요.', 'related': [['/blog/residential-rent-raise-one-year-rule-2026.html', '최근 월세가 올랐다면 집주인이 증액을 청구할 수 있는 시기와 인상 한도를 확인해 보세요.'], ['/blog/jeonse-notice-delivery-proof-2026.html', '해지 통지를 우편으로 받았다면 내용증명 발송 기록과 배달 내역이 각각 무엇을 보여 주는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '경력증명서_발급_사용증명서_3년_급여제외_2026', 'slug': 'employment-certificate-request-three-years-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기 열기', 'ctaHeading': '이직할 회사가 제안한 연봉을 비교해 보세요', 'ctaDescription': '제안받은 연봉을 각각 입력하고 같은 조건에서 예상 월 실수령액이 얼마나 달라지는지 비교해 보세요.', 'related': [['/blog/employment-contract-signed-no-copy-2026.html', '입사할 때 근로계약서에 서명만 하고 사본을 받지 못했다면 회사에 어떤 자료를 요청할지 확인해 보세요.'], ['/blog/earned-income-withholding-receipt-last-pay-deadline-2026.html', '전 직장에서 받은 급여와 세금을 확인해야 한다면 마지막 급여 지급일을 기준으로 근로소득 원천징수영수증 발급 기한을 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '수습기간_해고_구두통보_서면통지_5인_2026', 'slug': 'probation-dismissal-written-notice-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기 열기', 'ctaHeading': '이직을 고려한다면 연봉별 실수령액을 비교해 보세요', 'ctaDescription': '현재 연봉과 이직할 때 예상하는 연봉을 각각 입력해 같은 부양가족 수와 비과세 조건에서 예상 월 실수령액이 얼마나 달라지는지 확인하세요.', 'related': [['/blog/dismissal-notice-pay-2026.html', '30일 전에 예고를 받지 못했다면 해고예고수당을 받을 수 있는지, 30일분 통상임금은 어떻게 계산하는지 확인하세요.'], ['/blog/unfair-dismissal-relief-deadline-2026.html', '부당해고 구제신청을 검토하고 있다면 해고일과 통지서를 받은 날이 다를 때 신청 기한을 언제부터 세는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속세_신고기한_사망한_달_말일_6개월_2026', 'slug': 'inheritance-return-end-of-month-deadline-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html', 'ctaLabel': '상속세 예상액 계산하기', 'ctaHeading': '신고기한까지 준비할 세금은 얼마일까요?', 'ctaDescription': '상속재산과 채무, 공제 항목을 입력하면 예상 세액을 확인할 수 있습니다. 계산기에서는 신고기한을 계산하지 않습니다.', 'related': [['/blog/inheritance-tax-extended-installments-eligibility-2026.html', '세금을 한 번에 내기 어렵다면 납부할 금액에 따라 분납과 연부연납 중 어떤 방법을 쓸 수 있는지 확인하세요.'], ['/blog/inheritance-asset-lookup-deadline-2026.html', '고인의 예금이나 대출 내역을 더 찾아야 한다면 안심상속으로 조회할 수 있는 항목과 신청기한을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'normalizeRelatedAmounts': True, 'modified': '2027-01-01', 'relatedImageAlt': {'/blog/inheritance-tax-extended-installments-eligibility-2026.html': '집 모형과 계산기, 동전 옆에 상속세 몇 번에라고 적힌 그림', '/blog/inheritance-asset-lookup-deadline-2026.html': '안심상속 신청 기한 1년 문구와 달력, 봉투, 집 열쇠'}},
    {'file': '형제간_증여세_기타친족_공제한도_2026', 'slug': 'sibling-gift-other-relatives-deduction-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '기타 친족 증여세 예상액 계산하기', 'ctaHeading': '기타 친족에게 처음 증여받을 때 세액은 얼마일까?', 'ctaDescription': '관계를 ‘기타 친족’으로 선택하세요. 다른 형제에게 받을 때 쓴 공제액은 자동 반영되지 않으므로 잔여 한도를 따로 계산해야 합니다. 동일인 기증여액에 다른 형제가 준 돈을 넣지 마세요.', 'related': [['/blog/cash-gift-tax-filing-deadline-2026.html', '12월에 받은 현금을 신고할 때 준비할 자료와 납부 기한을 확인하세요.'], ['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '부모와 조부모에게 차례로 증여받은 경우 직계존속 공제 한도를 어떻게 나누는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '헬스장_환불_기간권_경과일수_위약금_2026', 'slug': 'gym-membership-cancellation-days-used-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '월 실수령액 계산기로 예산 잡기', 'ctaHeading': '다음 운동비로 매달 얼마를 쓸 수 있을까요?', 'ctaDescription': '월 실수령액을 확인하고 고정 지출을 뺀 뒤 다음 이용권에 쓸 예산을 정해 보세요. 이 계산기는 헬스장 환불액을 계산하지 않습니다.', 'related': [['/blog/credit-card-installment-payment-dispute-2026.html', '헬스장 폐업 후에도 카드 할부금이 청구된다면 남은 할부금 계산법과 항변권을 행사할 수 있는 조건을 확인하세요.'], ['/blog/gym-pt-culture-tax-deduction.html', '운동 시설 이용권과 PT를 함께 결제했다면 소득공제 대상 금액을 어떻게 구분하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/gym-pt-culture-tax-deduction.html': '청록색 배경에 흰색 ‘헬스장 공제’ 문구와 노란 밑줄이 있고 오른쪽에 영수증과 케틀벨이 있는 그림'}},
    {'file': '학원비_환불_교습시간_계산_2026', 'slug': 'academy-tuition-refund-hours-elapsed-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '월 실수령액 계산하기', 'ctaHeading': '다음 학원비는 월 실수령액에서 얼마를 쓸 수 있을까?', 'ctaDescription': '예상 월 실수령액에서 매달 나가는 고정비와 생활비를 빼고 다음 학원비 예산을 정해 보세요. 이 계산기로 학원비 환불액을 계산할 수는 없습니다.', 'related': [['/blog/gym-membership-cancellation-days-used-2026.html', '헬스장 기간권을 중도 해지할 때 이용 일수를 어떻게 세는지 학원의 교습시간 기준과 비교해 보세요.'], ['/blog/credit-card-installment-payment-dispute-2026.html', '헬스장이 폐업했을 때 카드사에 남은 할부금 지급을 거절할 수 있는 조건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '보험_청약철회_보험증권_수령일_청약일_2026', 'slug': 'insurance-withdrawal-two-deadlines-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '급여 실수령액으로 월 보험료 예산 점검하기', 'ctaHeading': '매달 보험료로 얼마까지 쓸 수 있을까요?', 'ctaDescription': '급여 실수령액 계산기로 예상 월급을 확인하고 주거비와 생활비를 뺀 뒤, 기존 보험료와 새 보험료를 합쳐 매달 감당할 수 있는지 점검해 보세요. 이 계산기는 보험 청약철회 기한을 계산하지 않습니다.', 'related': [['/blog/lapsed-insurance-reinstatement-refund-2026.html', '기존 보험의 납입을 중단했다가 다시 보장을 받으려면 부활을 신청할 수 있는 기간과 조건을 확인하세요.'], ['/blog/loan-withdrawal.html', '신용대출도 철회를 고민 중이라면 대출금을 돌려줄 때 드는 비용을 중도상환과 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/loan-withdrawal.html': '중도상환과 계약철회 버튼이 나란히 보이는 은행 앱과 대출 후 7일을 표시한 달력'}},
    {'file': '퇴직금_소멸시효_3년_퇴직일_기산_2026', 'slug': 'unpaid-severance-limitation-three-years-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '퇴직금 추정액 확인하기', 'ctaHeading': '회사 정산서와 퇴직금 추정액 비교하기', 'ctaDescription': '근무 기간과 임금 자료를 입력해 퇴직금 추정액을 회사 정산서와 비교해 보세요. 계산기로 소멸시효를 계산하거나 법적으로 받을 금액을 확정할 수는 없습니다.', 'related': [['/blog/severance-payment-fourteen-day-agreement-2026.html', '회사가 다음 월급날에 퇴직금을 주겠다고 했다면 지급기한 14일을 연장하려면 어떤 합의가 필요한지 확인하세요.'], ['/blog/simplified-wage-arrears-payment-2026.html', '밀린 월급과 퇴직금이 총 1,200만 원인 사례로 간이대지급금의 항목별 한도와 총한도를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '휴일대체_토요일_휴무일_교대근무표_2026', 'slug': 'public-holiday-substitution-written-agreement-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기로 평소 주급 확인하기', 'ctaHeading': '평소 근무 일정으로 주급은 얼마일까요?', 'ctaDescription': '시급과 하루 근무시간, 주 근무일수를 입력하고 주휴수당 포함 여부를 선택해 예상 주급을 확인하세요. 계산기에는 휴일근로 가산액이 반영되지 않으므로 본문 산식에 따라 따로 계산하세요. 휴일대체가 적법했는지는 변경 전 근무표와 서면합의 등을 확인해야 합니다.', 'related': [['/blog/holiday-work-over-eight-hours-pay-2026.html', '성탄절에 10시간 일했다면 8시간까지와 그 이후의 가산액을 나누어 월급 외에 받을 금액을 계산해 보세요.'], ['/blog/compensatory-leave-overtime-conversion-2026.html', '회사가 수당 대신 휴가를 제안했다면 연장근로 2시간을 예로 들어 가산분이 휴가 시간에 어떻게 반영되는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/compensatory-leave-overtime-conversion-2026.html': '왼쪽에 ‘연장 2시간’과 ‘휴가 3시간?’이 두 줄로 적혀 있고 오른쪽에 주황색 탁상시계와 초록색 체크 표시가 있는 탁상달력이 놓인 그림'}},
    {'file': '출산휴가_연차_출근율_계산_2026', 'slug': 'maternity-leave-annual-attendance-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/blog/unused-leave-pay-final-month-2026.html', 'ctaLabel': '미사용 연차수당 계산기 이용하기', 'ctaHeading': '남은 연차로 미사용 연차수당 추정하기', 'ctaDescription': '연차대장의 잔여 일수를 확인했다면 아래 글의 계산기에 시급, 하루 근로시간, 미사용 연차 일수와 기지급액을 입력해 보세요. 계산 결과는 추정액이며 연차 발생 일수나 수당 지급 대상 여부를 확정할 수 없습니다.', 'related': [['/blog/annual-leave-monthly-accrual-under-one-year-2026.html', '입사 첫해 한 달 개근으로 생기는 연차와 1년을 채운 뒤 생기는 15일을 구분해 보세요.'], ['/blog/unused-annual-leave-promotion-pay-2026.html', '회사에서 남은 연차를 쓰라는 안내를 받았다면 사용촉진 절차가 수당 지급에 어떤 영향을 주는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '반품_배송비_단순변심_오배송_2026', 'slug': 'domestic-shopping-return-shipping-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/blog/domestic-shopping-return-shipping-2026.html#return-estimate', 'ctaLabel': '반품 사유별 환급액 다시 비교하기', 'ctaHeading': '내 주문의 예상 환급액은 얼마일까요?', 'ctaDescription': '위쪽 비교기에 상품가와 회수비를 입력해 단순변심과 오배송일 때의 예상 환급액을 반품 신청 화면과 대조해 보세요.', 'related': [['/blog/overseas-return-customs-vat-refund.html', '해외직구 상품을 돌려보냈다면 관세와 부가세를 환급받을 수 있는 조건과 신청서류를 확인하세요.'], ['/blog/credit-card-installment-payment-dispute-2026.html', '할부로 결제한 헬스장이 폐업했다면 카드사에 지급을 거절할 수 있는 남은 할부금과 요건을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'inlineTool': 'return-shipping-example', 'relatedImageAlt': {'/blog/overseas-return-customs-vat-refund.html': '직구 반품 세금 문구와 운동화가 든 택배 상자, 지구본, 관세·세금 영수증'}},
    {'file': '신용카드_연회비_환불_일할계산_2026', 'slug': 'credit-card-annual-fee-refund-proration-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/blog/credit-card-annual-fee-refund-proration-2026.html#fee-estimate', 'ctaLabel': '연회비 일할 계산기 열기', 'ctaHeading': '해지일 기준 연회비 환불액 계산하기', 'ctaDescription': '납부한 연회비와 부과 기간의 전체 일수, 해지일부터 남은 일수를 입력해 보세요. 제외할 비용이 없다고 가정한 예상액을 카드사의 정산 안내와 비교할 수 있습니다.', 'related': [['/blog/lost-credit-card-unauthorized-charge-lookback-2026.html', '카드 분실로 해지를 고민한다면 분실 신고 전 부정사용 금액의 보상 범위를 확인하세요.'], ['/blog/credit-card-installment-payment-dispute-2026.html', '할부로 구입한 상품을 받지 못했다면 남은 할부금의 지급을 거절할 수 있는 요건을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'inlineTool': 'annual-fee-example'},
    {'file': '상조_해약환급금_영업정지_위약금_2026', 'slug': 'prepaid-funeral-plan-refund-termination-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-20', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/blog/prepaid-funeral-plan-refund-termination-2026.html#refund-check', 'ctaLabel': '상조 납입액과 환급 안내액 차이 계산하기', 'ctaHeading': '납입액과 안내받은 환급액은 얼마나 차이 날까요?', 'ctaDescription': '같은 상조 계약의 납입증명서와 환급 안내문을 준비하세요. 두 금액의 차이를 구한 뒤 업체의 정산 내역과 비교해 보세요.', 'related': [['/blog/credit-card-installment-payment-dispute-2026.html', '별도 카드 할부계약에서 남은 할부금 지급을 거절할 수 있는지 헬스장 폐업 사례로 살펴보세요.'], ['/blog/inheritance-funeral-expense-deduction-2026.html', '장례를 치른 뒤 상속세를 신고한다면 실제 지출한 장례식장 비용과 봉안 비용의 공제 한도를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'inlineTool': 'funeral-refund-check'},
    {'file': '고용보험_자격이력내역서_일용근로내역서_2026', 'slug': 'employment-insurance-history-vs-daily-record-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=14920000084', 'ctaLabel': '정부24 고용·산재보험 제증명 발급 안내 보기', 'ctaHeading': '일한 달의 일용근로내역서가 필요하신가요?', 'ctaDescription': '정부24에서 고용보험 일용근로내역서의 신청 방법을 확인하세요. 조회할 때는 급여를 받은 달과 실제 일한 달을 구분하세요.', 'related': [['/blog/employment-certificate-request-three-years-2026.html', '이전 회사에서 맡았던 업무까지 증명해야 한다면 급여를 제외하고 경력증명서를 요청하는 방법을 확인하세요.'], ['/blog/employment-separation-certificate-ten-day-request-2026.html', '실업급여 신청을 위해 이직확인서를 기다리고 있다면 회사의 제출 기한과 고용센터의 처리 기간을 구분해 보세요.'], ['/blog/unemployment-benefit-180-paid-days-2026.html', '고용보험 가입 기간을 보고 실업급여 요건이 궁금해졌다면 주 5일 근무 사례로 피보험 단위기간 180일을 세는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '여신거래_안심차단_신용카드_신규발급_2026', 'slug': 'credit-transaction-block-release-before-loan-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 계산기로 월 상환액 비교하기', 'ctaHeading': '상환 기간에 따라 매달 얼마를 내게 될까요?', 'ctaDescription': '대출금과 금리를 입력하고 기간을 바꿔 월 상환액을 비교하세요. 계산기에는 여신거래 안심차단 해제 기능이 없습니다.', 'related': [['/blog/lost-credit-card-unauthorized-charge-lookback-2026.html', '이미 발급받은 카드를 잃어버렸다면 분실신고 전 60일 이내 결제에 대한 보상 기준을 확인하세요.'], ['/blog/loan-withdrawal.html', '대출을 받은 뒤 계획이 바뀌었다면 대출계약철회와 중도상환의 절차와 비용을 비교해 보세요.'], ['/blog/loan-prepayment-fee-three-year-rule-2026.html', '대출금을 일찍 갚을 계획이라면 중도상환수수료의 3년 기준이 어떻게 적용되는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '폐업사실증명원_발급_휴업사실증명_2026', 'slug': 'closed-business-certificate-vs-suspension-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=12100000019', 'ctaLabel': '정부24 폐업사실증명 발급 안내 보기', 'ctaHeading': '폐업 신고가 처리됐나요?', 'ctaDescription': '정부24에서 폐업사실증명 신청 방법과 방문할 때 필요한 서류를 확인하세요.', 'related': [['/blog/business-registration-reissue-or-certificate-2026.html', '거래처에서 사업자등록 서류를 요청했다면 사업자등록증을 다시 발급받을 때와 사업자등록증명을 제출할 때의 차이를 확인하세요.'], ['/blog/business-closure-vat-deadline-2026.html', '폐업 후 부가가치세 신고를 앞두고 있다면 12월에 문을 닫은 사례로 신고 기한을 계산해 보세요.'], ['/blog/license-registration-tax-online-store-closure-2027.html', '온라인 쇼핑몰을 정리했다면 통신판매업 폐업 시점에 따라 다음 해 1월 등록면허세가 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '주택임대차보호법_임대인변경_보증금반환_승계_2026', 'slug': 'home-sale-landlord-deposit-succession-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/commission', 'ctaLabel': '부동산 중개수수료 계산기로 이사 예산 잡기', 'ctaHeading': '다음 집 중개수수료는 얼마나 준비해야 할까요?', 'ctaDescription': '다음 집의 거래 조건을 입력해 이사 예산에 포함할 중개수수료를 추산해 보세요.', 'related': [['/blog/leasehold-registration-order-2026.html', '임차권등기명령 신청을 준비한다면 어떤 비용이 드는지 항목별로 확인하세요.'], ['/blog/move-in-fixed-date-lease-priority.html', '전입신고와 확정일자가 보증금 보호에 각각 어떤 역할을 하는지 살펴보세요.'], ['/blog/hug-jeonse-guarantee-performance-claim-2026.html', 'HUG 전세보증금반환보증에 가입했다면 이행청구 요건과 준비 서류를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '자동이체_해지_당일_출금_확인_2026', 'slug': 'autopay-cancellation-withdrawal-day-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 계산기로 월 상환액 계산하기', 'ctaHeading': '같은 계좌에서 대출금도 갚고 있나요?', 'ctaDescription': '대출 금액과 금리, 기간, 상환 방식을 입력해 월 예상 상환액을 구하고 통신비와 함께 계좌에 얼마를 남겨 둘지 계획해 보세요.', 'related': [['/blog/telecom-unclaimed-refund-2026.html', '통신사 이용계약을 끝냈다면 해지 후 남은 미환급금을 스마트초이스에서 조회하는 순서를 살펴보세요.'], ['/blog/inherited-account-autopay-restrictions-2026.html', '가족이 사망한 뒤 고인의 계좌에서 요금이 빠져나갈지 걱정된다면 상속인 금융거래 조회와 자동이체 제한의 관계를 확인하세요.'], ['/blog/credit-card-annual-fee-refund-proration-2026.html', '자동납부에 쓰던 신용카드까지 해지할 계획이라면 연회비 환불액을 계산할 때 어떤 비용이 빠지는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '보험금_청구기간_보험료_청구권_소멸시효_2026', 'slug': 'insurance-benefit-claim-vs-premium-limitation-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 연말정산 계산기로 의료비 공제 효과 추정하기', 'ctaHeading': '연말정산 예산에 의료비 공제를 얼마나 반영할까요?', 'ctaDescription': '총급여와 공제 대상 의료비를 입력해 의료비 공제가 예상 세액에 미치는 영향을 가늠해 보세요.', 'related': [['/blog/unclaimed-insurance-maturity-interest-2026.html', '받지 않은 만기보험금이 있다면 그대로 둘 때 이자가 어떻게 달라지는지 살펴보세요.'], ['/blog/lapsed-insurance-reinstatement-refund-2026.html', '보험료가 밀려 계약이 실효됐다면 부활을 신청할 수 있는 기간과 조건을 확인하세요.'], ['/blog/medical-expense-tax-credit-3-percent.html', '실손보험금을 받았다면 연말정산에서 의료비를 어떻게 조정하고 총급여 3% 기준을 적용하는지 예시로 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '교육급여_바우처_사용처_제한업종_결제_2026', 'slug': 'education-voucher-merchant-restrictions-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 연말정산 계산기로 예상 세액 계산하기', 'ctaHeading': '연말정산 때 따로 공제받을 교육비가 있나요?', 'ctaDescription': '위 사례의 교재값이나 바우처 사용액이 교육비 세액공제 대상이라는 뜻은 아닙니다. 별도로 공제 요건을 충족한 교육비가 있다면 그 금액을 입력해 연말정산 세액을 추산해 보세요.', 'related': [['/blog/education-benefit-income-threshold-2027.html', '내년에도 교육급여를 받을 수 있을지 궁금하다면 가구원 수에 따른 2027년 소득인정액 기준을 확인하세요.'], ['/blog/elementary-arts-academy-tax-credit.html', '자녀의 태권도나 피아노 학원비를 따로 냈다면 2026년 교육비 세액공제 대상과 계산 예시를 살펴보세요.'], ['/blog/culture-nuri-card-balance-2026.html', '문화누리카드도 함께 쓴다면 교육급여 바우처와 사용 기한이 다르므로 남은 지원금과 마감일을 따로 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/elementary-arts-academy-tax-credit.html': '왼쪽에 남색으로 ‘태권도비도 공제?’라고 적혀 있고 오른쪽 창가 나무 선반 위에 노란 태권도 띠가 둥글게 말려 있는 사진'}},
    {'file': '지급명령_이의신청_송달일_2주_일부이의_2026', 'slug': 'payment-order-debtor-objection-service-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 계산기로 상환 방식별 월 납입액 비교하기', 'ctaHeading': '상환 방식에 따라 매달 갚는 금액은 어떻게 달라질까요?', 'ctaDescription': '같은 대출금과 금리, 기간을 적용해 원리금균등과 원금균등 방식의 예상 상환액을 비교해 보세요. 실제 연체액과 법원 청구액은 별도로 확인해야 합니다.', 'related': [['/blog/lease-deposit-payment-order-objection-2026.html', '전세보증금을 돌려받으려는 채권자라면 임대인이 이의한 뒤 소송으로 넘어가는 절차를 확인하세요.'], ['/blog/rapid-debt-adjustment-before-delinquency-2026.html', '상환 일정도 조정해야 한다면 연체 전과 연체 초기의 신속채무조정 신청 요건을 비교해 보세요.'], ['/blog/jeonse-notice-delivery-proof-2026.html', '전세 계약 해지 통지를 보냈다면 발송 영수증과 상대방에게 도달한 사실을 입증하는 자료의 차이를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '근로계약서_보관기간_기산일_근로관계종료_2026', 'slug': 'employment-contract-retention-after-exit-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '퇴직금 계산기로 예상 퇴직금 확인하기', 'ctaHeading': '근로관계가 끝난 뒤 퇴직금은 얼마일까요?', 'ctaDescription': '계약서 보관기간과 별도로 퇴직금이 궁금하다면 입사일과 퇴직일, 임금 자료를 바탕으로 예상 퇴직금을 계산해 보세요.', 'related': [['/blog/employment-contract-signed-no-copy-2026.html', '계약서에 서명했지만 사본을 받지 못했다면 근로계약서 미작성과 미교부를 어떻게 구분하는지 확인하세요.'], ['/blog/employment-certificate-request-three-years-2026.html', '퇴사 후 경력증명서가 필요하다면 발급을 요청할 수 있는 기간과 급여를 빼고 요청하는 방법을 살펴보세요.'], ['/blog/unpaid-severance-limitation-three-years-2026.html', '아직 받지 못한 퇴직금이 있다면 소멸시효 3년을 계산할 때 지급기한 14일을 더해도 되는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '양육비_이행명령_미지급액_관할_2026', 'slug': 'child-support-family-court-performance-order-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://ecfs.scourt.go.kr/', 'ctaLabel': '대한민국 법원 전자소송포털 가사서류 보기', 'ctaHeading': '양육비 이행명령 신청서 찾기', 'ctaDescription': '서류제출 메뉴의 가사서류에서 ‘이행명령 신청서(금전지급의무 불이행)’ 양식을 확인하세요.', 'related': [['/blog/child-support-advance-partial-payment-2026.html', '양육비 일부를 받은 달이 있다면 선지급 심사에서 입금 내역을 어떻게 보는지 살펴보세요.'], ['/blog/single-parent-child-support-income-threshold-2027.html', '한부모가족 아동양육비 지원도 알아보고 있다면 2027년 가구별 소득 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '육아휴직_복직_부서변경_같은수준임금_2026', 'slug': 'parental-leave-return-reassignment-pay-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉 실수령액 계산기', 'ctaHeading': '복직 후 예상 실수령액 계산하기', 'ctaDescription': '복직 후 예상 연봉을 입력해 세금과 사회보험료 등을 뺀 월 실수령액을 추정해 보세요. 계산 결과로 부서 변경의 적법성을 판단할 수는 없습니다.', 'related': [['/blog/variable-pay-wage-statement-calculation-2026.html', '임금명세서의 지급액과 공제 내역을 통장 입금액과 대조하는 방법을 확인하세요.'], ['/blog/parental-leave-health-insurance-2026.html', '복직 후 건강보험료 정산으로 입금액이 줄었다면 정산 대상 기간과 분할납부 조건을 살펴보세요.'], ['/blog/employment-contract-signed-no-copy-2026.html', '휴직 전 근로계약서에 서명만 하고 사본을 받지 못했다면 회사에 요청할 내용을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '장애인연금_신청월_지급개시_첫입금_2026', 'slug': 'disability-pension-application-month-payment-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/', 'ctaLabel': '복지로 바로가기', 'ctaHeading': '장애인연금 신청 방법 확인하기', 'ctaDescription': '복지로에서 ‘장애인연금’을 검색해 지원 대상과 신청 방법을 확인하세요.', 'related': [['/blog/disability-pension-age-65-transition-2026.html', '65세 생일을 앞두고 있다면 장애인연금에서 기초연금으로 전환할 때 필요한 절차를 살펴보세요.'], ['/blog/national-pension-disability-first-treatment-2026.html', '국민연금 장애연금을 알아보고 있다면 초진일이 왜 중요한지 확인하세요.'], ['/blog/disability-allowance-residential-facility-rates-2026.html', '보장시설에 거주한다면 장애수당의 지급 기준도 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전자세금계산서_발급기한_월합계_전송기한_2026', 'slug': 'electronic-tax-invoice-issue-vs-transmit-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/vat', 'ctaLabel': '일반과세자 부가세 계산기', 'ctaHeading': '월합계 거래의 매출세액 계산하기', 'ctaDescription': '일반과세자를 선택하고 매출 공급가액에 100만 원을 넣어 매출세액 10만 원을 확인해 보세요. 이 금액은 해당 거래의 매출세액으로, 최종 납부세액과 다를 수 있습니다. 발급·전송 기한은 위 사례처럼 날짜를 따로 확인하세요.', 'related': [['/blog/corrected-tax-invoice-return-vs-cancellation-2026.html', '발급 후 상품 일부가 돌아왔다면 수정세금계산서에 적을 환입일을 확인하세요.'], ['/blog/simplified-vat-first-period-tax-invoice-2026.html', '간이과세자로 사업을 시작했다면 언제부터 세금계산서를 발급할 수 있는지 살펴보세요.'], ['/blog/early-vat-refund-equipment-deadline-2026.html', '설비를 구입하고 부가세 조기환급을 신청했다면 환급기한 15일을 언제부터 세는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '실업급여_대기기간_실업신고일_주말_7일_2026', 'slug': 'unemployment-benefit-seven-day-waiting-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.work24.go.kr/cm/main.do', 'ctaLabel': '고용24 바로가기', 'ctaHeading': '실업 신고와 실업인정 절차 확인하기', 'ctaDescription': '고용24의 ‘실업급여’ 메뉴에서 수급자격 신청과 실업인정 절차를 확인하세요.', 'related': [['/blog/unemployment-benefits-late-claim-window-2026.html', '퇴사 후 신청이 늦어졌다면 남은 수급기간에 소정급여일수를 모두 채울 수 있는지 확인해 보세요.'], ['/blog/unemployment-recognition-job-activity-evidence-2026.html', '온라인 특강으로 재취업활동을 준비한다면 실업인정에 필요한 증빙을 살펴보세요.'], ['/blog/unemployment-benefit-one-day-work-report-2026.html', '실업인정 대상 기간에 하루라도 일했다면 근무 사실을 언제 신고해야 하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '긴급복지_주거지원_임시거소_비용지급_2026', 'slug': 'emergency-housing-temporary-accommodation-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-21', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://129.go.kr/counsel/counsel01.do', 'ctaLabel': '129 전화상담 안내 보기', 'ctaHeading': '오늘 머물 곳이 필요할 때 129에 상담하기', 'ctaDescription': '보건복지상담센터의 긴급복지지원 상담 시간과 전화 연결 방법을 확인하세요.', 'related': [['/blog/emergency-welfare-job-loss-conditions-2026.html', '배우자가 실직해 생활비가 부족하다면 남은 가족의 월급이 생계지원 심사에 어떻게 반영되는지 살펴보세요.'], ['/blog/emergency-medical-support-before-discharge-2026.html', '갑작스러운 입원으로 병원비가 걱정된다면 퇴원 전에 의료지원 대상 비용과 간병비 포함 여부를 확인하세요.'], ['/blog/housing-benefit-rent-calculation-2027.html', '매달 내는 월세가 부담된다면 2027년 주거급여의 1인 가구 소득 기준과 임차급여 계산 예시를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '종합소득세_세율_과세표준_5천만원_누진공제_2026', 'slug': 'income-tax-progressive-deduction-table-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/comprehensive.html', 'ctaLabel': '종합소득세 계산기 열기', 'ctaHeading': '내 과세표준과 산출세액 계산하기', 'ctaDescription': '소득금액과 소득공제 합계를 입력해 과세표준을 확인하고, 예상 산출세액을 구간별로 계산한 금액과 비교해 보세요.', 'related': [['/blog/november-income-tax-interim-payment.html', '11월에 받은 중간예납 고지서의 금액이 어떻게 정해졌는지 계산 예시로 확인해 보세요.'], ['/blog/income-tax-penalty-late-filing.html', '신고 기한을 넘겼다면 신고가 늦어진 경우와 납부가 늦어진 경우의 가산세를 구분해 계산해 보세요.'], ['/blog/other-income-tax-8-8-guide.html', '강연료나 원고료를 받았다면 필요경비를 반영한 뒤 8.8%가 원천징수되는 과정을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '지방세_납세증명서_세목별_과세증명_2026', 'slug': 'local-tax-clearance-vs-assessment-certificate-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=13100000056&HighCtgCD=&tp_seq=01', 'ctaLabel': '정부24 지방세 납세증명서 발급', 'ctaHeading': '정부24에서 지방세 납세증명서 신청하기', 'ctaDescription': '제출처에서 지방세 체납 여부를 확인하기 위해 납세증명서를 요청했다면 정부24에서 신청 방법을 확인하세요.', 'related': [['/blog/national-tax-certificate-short-validity-2026.html', '국세 납세증명서도 함께 제출한다면 발급받은 서류의 유효기간을 확인해 보세요.'], ['/blog/income-certificate-receipts-vs-income-2026.html', '대출 심사용 소득금액증명원에 적힌 금액이 총급여와 다른 이유를 살펴보세요.'], ['/blog/business-registration-reissue-or-certificate-2026.html', '사업자 서류도 요청받았다면 사업자등록증 재발급과 사업자등록증명 발급을 구분해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '아동수당_해외체류_90일_지급정지_귀국월_2026', 'slug': 'child-benefit-overseas-stay-90-days-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1032765505', 'ctaLabel': '아동수당법 제13조 보기', 'ctaHeading': '아동수당 지급 정지 기간 확인하기', 'ctaDescription': '아이가 해외에 90일 이상 머물 때 지급이 정지되는 기간과 신청 당시 이미 해외에 있던 아이의 체류 기간 계산 기준을 확인하세요.', 'related': [['/blog/parent-benefit-daycare-difference-2026.html', '귀국 후 아이가 어린이집에 다닌다면 월령과 소속 반에 따라 부모급여 차액이 어떻게 달라지는지 살펴보세요.'], ['/blog/first-meeting-voucher-expiry-2026.html', '첫만남이용권을 늦게 받았다면 아이의 출생일을 기준으로 언제까지 쓸 수 있는지 확인해 보세요.'], ['/blog/diaper-voucher-sixty-day-application-2026.html', '아이를 낳고 60일이 지나 기저귀 바우처를 신청할 때 몇 달분을 받을 수 있는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '주민세_종업원분_급여총액_월평균_면세점_2026', 'slug': 'resident-tax-payroll-monthly-average-threshold-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1033923293', 'ctaLabel': '지방세법 제84조의4 보기', 'ctaHeading': '주민세 종업원분 면세점 확인하기', 'ctaDescription': '사업소별로 어느 기간의 급여를 평균하는지, 월평균이 면세점과 같을 때도 면세되는지 조문에서 확인하세요.', 'related': [['/blog/resident-tax-august-guide.html', '8월에 내는 주민세 개인분과 사업소분은 각각 누가 얼마를 내는지 확인해 보세요.'], ['/blog/childcare-allowance-tax-exemption.html', '급여대장에 보육수당이 있다면 자녀 수에 따라 비과세되는 금액을 계산해 보세요.'], ['/blog/welfare-points-income-tax.html', '복지포인트를 지급한 주체에 따라 근로소득에 포함되는 범위가 어떻게 달라지는지 살펴보세요.']], 'relatedImageAlt': {'/blog/childcare-allowance-tax-exemption.html': '파란색 바탕에 흰 글씨로 쓴 ‘보육수당 비과세 한도’ 문구와 아이 두 명의 실루엣이 담긴 흰색 서류, 연두색 종이 그림'}, 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '증여세_분납_한도_2차_납부기한_2026', 'slug': 'gift-tax-installments-second-payment-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/gift.html', 'ctaLabel': '증여세 계산기 열기', 'ctaHeading': '성년 자녀가 현금 1억 5,100만 원을 받으면 얼마를 낼까요?', 'ctaDescription': '증여연도는 2026년, 증여자 관계는 「직계존속 → 성년 수증자」를 선택하세요. 이번 증여가액에 151,000,000원을 입력하고 기증여액은 비워 두세요. 혼인·출산 공제는 선택하지 않고 「자진신고 세액공제 (3%)」를 체크하면 989만 4천 원이 나옵니다.', 'related': [['/blog/cash-gift-tax-filing-deadline-2026.html', '12월에 현금을 받았다면 신고기한과 함께 이체 내역 등 신고에 필요한 자료를 확인하세요.'], ['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '부모와 조부모에게 각각 돈을 받았다면 5천만 원 중 공제받을 수 있는 금액이 얼마나 남았는지 살펴보세요.'], ['/blog/child-gift-listed-shares-valuation-2026.html', '상장주식을 받았다면 증여일 전후 각 2개월의 종가로 증여가액을 계산하는 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'modified': '2027-01-02', 'relatedImageAlt': {'/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림', '/blog/gift-deduction-grandparent-parent-shared-limit-2026.html': '‘증여세 공제 따로 5천?’ 문구와 아버지와 할머니의 증여를 나타내는 두 봉투', '/blog/child-gift-listed-shares-valuation-2026.html': '파란 배경에 ‘주식 증여’와 ‘당일 종가?’ 문구, 선물 상자와 주가 그래프가 있는 그림'}},
    {'file': '사업자등록_정정_임차사업장_이전_주소변경_2026', 'slug': 'business-registration-office-relocation-correction-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://nts.go.kr/nts/cm/cntnts/cntntsView.do?cntntsId=7779&mi=2446', 'ctaLabel': '국세청 사업자등록 정정 안내 보기', 'ctaHeading': '사업장 이전 신고 방법 확인하기', 'ctaDescription': '정정신고서 양식을 내려받고 손택스에서 변경할 수 있는 항목과 사유별 등록증 재교부 기간을 확인하세요.', 'related': [['/blog/business-registration-reissue-or-certificate-2026.html', '이전한 뒤 거래처에서 사업자등록 서류를 요청했다면 등록증과 등록증명의 차이를 확인하세요.'], ['/blog/vat-business-card-registration-before-2026.html', '사무실 집기를 산 뒤 사업용 신용카드를 등록했다면 등록 전 결제분의 부가세 공제 요건을 살펴보세요.'], ['/blog/simplified-vat-first-period-tax-invoice-2026.html', '사업을 새로 시작한 간이과세자라면 세금계산서 발급 시점을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '비대면_계좌개설_안심차단_기존통장_이체_2026', 'slug': 'remote-account-opening-block-existing-transfers-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.payinfo.or.kr/guide/useguideAcntBlck.do?menu=26', 'ctaLabel': '금융결제원 이용 안내 보기', 'ctaHeading': '비대면 계좌개설 안심차단 신청 전 확인하기', 'ctaDescription': '어카운트인포에서 비대면 계좌개설 안심차단을 신청할 때 필요한 인증서와 계좌 조건, 해제 방법을 확인하세요.', 'related': [['/blog/credit-transaction-block-release-before-loan-2026.html', '대출을 받거나 신용카드를 새로 만들 계획이라면 여신거래 안심차단이 적용되는 거래를 확인해 보세요.'], ['/blog/autopay-cancellation-withdrawal-day-2026.html', '자동이체를 해지한 날에도 요금이 빠져나갈 수 있는 이유와 출금 여부를 확인하는 방법을 알아보세요.'], ['/blog/protected-living-expense-account-monthly-cap-2026.html', '생계비계좌에 돈을 더 넣을 수 있는지 궁금하다면 이번 달 입금액과 현재 잔액을 구분해 한도를 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전대차_계약_집주인_동의_소부분_2026', 'slug': 'tenant-sublease-consent-room-exception-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&datClsCd=010102&joNo=062900&lsNm=%EB%AF%BC%EB%B2%95&mode=10', 'ctaLabel': '민법 제629조 보기', 'ctaHeading': '집주인 동의 없이 전대하면 어떻게 될까요?', 'ctaDescription': '임차인이 집을 다시 빌려줄 때 적용되는 동의 원칙과 이를 어기면 집주인이 계약을 해지할 수 있다는 규정을 확인하세요.', 'related': [['/blog/home-lease-renewal-request-window-2026.html', '전셋집에 계속 살 계획이라면 집주인에게 계약 갱신을 요구할 수 있는 기간을 확인하세요.'], ['/blog/rent-tacit-renewal-tenant-notice-2026.html', '묵시적으로 갱신된 집에서 이사할 예정이라면 해지 통지 후 3개월을 언제부터 세는지 알아보세요.'], ['/blog/small-tenant-auction-priority-limits-2026.html', '빌린 집이 경매에 넘어갔다면 소액임차인의 보증금 최우선변제 요건과 지역별 한도를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '직장_내_괴롭힘_조사_중_유급휴가_2026', 'slug': 'workplace-harassment-paid-leave-investigation-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1035361829', 'ctaLabel': '근로기준법 제76조의3 보기', 'ctaHeading': '조사 중과 확인 후, 회사의 의무는 어떻게 달라질까요?', 'ctaDescription': '제3항과 제4항에서 피해근로자 보호조치의 요건을 비교하고, 제6항과 제7항에서 불리한 처우 금지와 비밀 유지 범위를 확인하세요.', 'related': [['/blog/unfair-dismissal-relief-deadline-2026.html', '신고 후 해고 통지를 받았다면 부당해고 구제신청 기한을 어느 날부터 계산하는지 살펴보세요.'], ['/blog/annual-leave-monthly-accrual-under-one-year-2026.html', '입사한 지 1년이 안 됐다면 보호조치와 별개로 매달 연차가 생기는 조건을 확인하세요.'], ['/blog/industrial-accident-temporary-disability-wage-2026.html', '업무상 질병으로 요양하며 일을 쉬었다면 산재 휴업급여 계산에 포함되는 기간을 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '소액사건심판_한도_일부청구_제한_2026', 'slug': 'small-claims-limit-split-claim-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://jifi.scourt.go.kr/foreigner/ko/html/proceedings/civil/small_claims_cases.html', 'ctaLabel': '대한민국 법원 소액재판 안내 보기', 'ctaHeading': '내 청구가 소액재판 대상인지 확인해 보세요', 'ctaDescription': '법원 안내에서 소액사건의 대상과 재판 절차를 살펴보고, 이행권고결정이 있을 때 진행 방식도 확인하세요.', 'related': [['/blog/lease-deposit-payment-order-objection-2026.html', '전세보증금을 돌려달라는 지급명령에 집주인이 이의를 제기했다면 새 소장이 필요한지 확인하세요.'], ['/blog/payment-order-debtor-objection-service-2026.html', '반대로 지급명령을 받았다면 송달일을 기준으로 이의신청 기간을 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '아동급식카드_서울_꿈나무카드_가맹점_조회_2026', 'slug': 'seoul-child-meal-card-store-search-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://dreamtree.shinhancard.com/waf/opendatam', 'ctaLabel': '신한카드 아동급식카드 가맹점 찾기', 'ctaHeading': '가까운 꿈나무카드 가맹점을 찾아보세요', 'ctaDescription': '첫 화면에서 이용 가능한 편의점을 확인하고, 식당을 찾으려면 서울시 꿈나무 카드를 선택하세요.', 'related': [['/blog/education-voucher-merchant-restrictions-2026.html', '교육급여 바우처로 학교 밖 서점에서 책을 사거나 온라인으로 결제할 때의 기준을 확인하세요.'], ['/blog/education-benefit-income-threshold-2027.html', '2027년 교육급여 신청을 준비한다면 가구원 수에 따른 소득기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '국세환급금_체납액_충당_동의_2026', 'slug': 'national-tax-refund-arrears-offset-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1027433089', 'ctaLabel': '국세기본법 제51조 보기', 'ctaHeading': '내 환급금에 적용된 충당 기준을 확인하세요', 'ctaDescription': '제2항에서 동의가 필요한 국세를, 제6항에서 충당 후 남은 환급금의 지급 기한을 확인하세요.', 'related': [['/blog/national-tax-refund-lookup-2026.html', '충당 후 남은 환급금을 받지 못했다면 홈택스에서 미수령 국세환급금을 조회하는 방법을 확인하세요.'], ['/blog/wetax-local-tax-refund-expiry-2026.html', '지방세 환급 안내문을 다시 받았다면 위택스에서 조회하는 방법과 소멸시효 계산 기준을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '사실증명_신고사실없음_무소득_증빙_2026', 'slug': 'no-tax-return-fact-certificate-vs-no-income-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=12100000352&HighCtgCD=', 'ctaLabel': '정부24 사실증명 발급', 'ctaHeading': '사실증명 신청 전에 필요한 서류를 확인하세요', 'ctaDescription': '신고사실없음의 신청 방법과 처리기간, 대리인이 방문할 때 필요한 서류를 확인할 수 있습니다.', 'related': [['/blog/income-certificate-receipts-vs-income-2026.html', '소득금액증명에 적힌 금액이 연봉보다 작다면 수입금액과 소득금액의 차이를 예시로 확인하세요.'], ['/blog/closed-business-certificate-vs-suspension-2026.html', '사업을 그만둔 사실을 증명해야 한다면 폐업사실증명과 휴업사실증명의 차이를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '공시송달_효력_첫_송달_같은_당사자_2026', 'slug': 'civil-public-service-first-repeat-effect-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=900438963', 'ctaLabel': '민사소송법 제196조 원문 보기', 'ctaHeading': '공시송달 효력이 생기는 날을 확인하세요', 'ctaDescription': '같은 당사자에게 처음 공시송달할 때와 그 뒤에 공시송달할 때 적용하는 기간을 조문에서 확인하세요.', 'related': [['/blog/jeonse-notice-delivery-proof-2026.html', '집주인에게 보낸 내용증명이 돌아왔다면 갱신거절 의사가 도달했음을 어떻게 입증할지 확인해 보세요.'], ['/blog/small-claims-limit-split-claim-2026.html', '받지 못한 돈을 소액사건으로 청구할 계획이라면 금액 한도와 일부청구 제한을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연차대체_연말_단체휴무_서면합의_2026', 'slug': 'annual-leave-substitution-company-shutdown-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-22', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029728247', 'ctaLabel': '근로기준법 제62조 원문 보기', 'ctaHeading': '연차대체에 필요한 서면합의 요건을 확인하세요', 'ctaDescription': '근로자대표와 서면으로 합의해 어떤 날을 연차유급휴가로 대체할 수 있는지 법 조문에서 확인할 수 있습니다.', 'related': [['/blog/unused-annual-leave-promotion-pay-2026.html', '회사에서 남은 연차를 쓰라는 안내를 받았다면 연차사용촉진 절차가 미사용 연차수당에 어떤 영향을 주는지 확인하세요.'], ['/blog/shutdown-allowance-average-wage-2026.html', '회사 사정으로 일을 쉬게 됐다면 휴업수당을 받을 수 있는 경우와 평균임금을 기준으로 수당을 계산하는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직연금_DC형_회사_부담금_연간_임금총액_2026', 'slug': 'dc-employer-contribution-wages-2026', 'category': 'finance', 'categoryLabel': '금융·투자', 'date': '2026-12-23', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1032588925', 'ctaLabel': '근로자퇴직급여 보장법 제20조 보기', 'ctaHeading': '회사 부담금의 최저액과 납입기일을 확인하세요', 'ctaDescription': '회사가 낼 부담금의 기준과 가입자의 추가 납입, 기일을 넘겼을 때 지연이자가 발생하는 기간을 확인할 수 있습니다.', 'related': [['/blog/retirement-pension-default-option-maturity-notice-2026.html', '퇴직연금 상품 만기가 지났다면 디폴트옵션 안내를 받기까지 4주와 안내를 받은 뒤 2주를 어떻게 세는지 살펴보세요.'], ['/blog/variable-pay-wage-statement-calculation-2026.html', '급여명세서에서 달마다 금액이 달라지는 수당을 찾았다면 임금명세서에 적힌 계산 방법을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '양도소득세_신고기한_아파트_양도차손_예정신고_2026', 'slug': 'property-loss-preliminary-gains-return-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-23', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/capital-gains.html', 'ctaLabel': '양도소득세 계산기 열기', 'ctaHeading': '아파트 매매금액으로 예상 세액을 계산해 보세요', 'ctaDescription': '양도가액과 취득가액, 필요경비를 입력해 예상 세액을 확인하세요. 예정신고기한은 실제 양도일을 기준으로 따로 확인하세요.', 'related': [['/blog/home-acquisition-tax-before-registration-2026.html', '아파트를 새로 샀다면 소유권이전등기 접수일에 따라 취득세 납부기한이 어떻게 달라지는지 확인해 보세요.'], ['/blog/cooperative-rental-home-sale-deadline-2026.html', '임대하던 집을 팔 계획이라면 상생임대주택 특례를 적용받기 위한 양도기한도 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '출산전후휴가_미숙아_100일_증빙_제출기한_2026', 'slug': 'preterm-birth-leave-extension-documents-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/salary.html', 'ctaLabel': '급여 실수령액 계산기 열기', 'ctaHeading': '복직 후 평소 월급은 얼마나 들어올까요?', 'ctaDescription': '복직 후 한 달을 온전히 근무할 때의 급여를 입력해 예상 실수령액을 확인하세요. 이 계산기로는 출산전후휴가 급여나 휴가 일수를 계산할 수 없습니다.', 'related': [['/blog/maternity-leave-pay-first-60-days-2026.html', '휴가 중 월급이 평소와 다르다면 첫 60일 동안 회사와 고용보험이 각각 얼마씩 부담하는지 살펴보세요.'], ['/blog/maternity-leave-annual-attendance-2026.html', '복직 후 쓸 수 있는 연차가 궁금하다면 출산전후휴가 기간을 출근율 계산에 어떻게 반영하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '지급명령_채무자주소_주소보정명령_소제기신청_2026', 'slug': 'payment-order-debtor-address-correction-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&datClsCd=010102&joNo=046600&lsNm=%EB%AF%BC%EC%82%AC%EC%86%8C%EC%86%A1%EB%B2%95&mode=10', 'ctaLabel': '민사소송법 제466조 읽기', 'ctaHeading': '주소보정명령을 받았다면 어느 조항을 볼까요?', 'ctaDescription': '제1항에서 채권자가 소제기신청을 할 수 있는 때를, 제2항에서 법원이 직권으로 사건을 소송에 부칠 수 있는 경우를 확인하세요.', 'related': [['/blog/civil-public-service-first-repeat-effect-2026.html', '소송에서 공시송달을 하게 됐다면 첫 공시송달과 두 번째부터의 효력 발생일을 비교해 보세요.'], ['/blog/payment-order-debtor-objection-service-2026.html', '채무자가 지급명령을 받았다면 송달일을 기준으로 이의신청 기간을 어떻게 세는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '부담부증여_전세보증금_반환채무_인수증빙_2026', 'slug': 'gift-with-tenant-deposit-debt-proof-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/gift.html', 'ctaLabel': '증여세 예상액 계산하기', 'ctaHeading': '자녀가 낼 증여세는 얼마일까요?', 'ctaDescription': '일반 증여세 예상액을 계산할 수 있습니다. 이 계산기로는 채무 인수를 입증하거나 부모의 양도소득세를 계산할 수 없습니다.', 'related': [['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '부모와 조부모에게 이미 받은 돈이 있다면 성년 자녀의 10년간 증여재산공제 한도가 얼마나 남았는지 살펴보세요.'], ['/blog/gift-tax-installments-second-payment-2026.html', '자녀가 증여세를 두 번에 나눠 내려면 두 번째로 낼 수 있는 금액과 납부 기한을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '계약직_2년_초과_기간제_무기계약_2026', 'slug': 'fixed-term-contract-two-years-exception-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&datClsCd=010102&joNo=000400&lsNm=%EA%B8%B0%EA%B0%84%EC%A0%9C%20%EB%B0%8F%20%EB%8B%A8%EC%8B%9C%EA%B0%84%EA%B7%BC%EB%A1%9C%EC%9E%90%20%EB%B3%B4%ED%98%B8%20%EB%93%B1%EC%97%90%20%EA%B4%80%ED%95%9C%20%EB%B2%95%EB%A5%A0&mode=10', 'ctaLabel': '기간제법 제4조 원문 보기', 'ctaHeading': '계약 기간을 합산하는 기준이 궁금하다면?', 'ctaDescription': '제1항에서 계속근로 기간을 합산하는 원칙과 예외를 읽고, 제2항에서 2년을 넘긴 경우의 계약 기간을 확인하세요.', 'related': [['/blog/employment-contract-signed-no-copy-2026.html', '첫 계약서에 서명만 하고 사본을 받지 못했다면 회사에 어떤 서류를 요청할지 확인하세요.'], ['/blog/employment-contract-retention-after-exit-2026.html', '퇴사 후 예전 계약서를 찾고 있다면 회사가 근로계약서를 보관하는 기간을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '복지멤버십_안내문자_개별급여_신청확인_2026', 'slug': 'welfare-membership-notice-vs-application-2026', 'category': 'other', 'categoryLabel': '지원금', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/', 'ctaLabel': '복지로 공식 홈페이지 열기', 'ctaHeading': '복지로에서 신청 내역을 찾아볼까요?', 'ctaDescription': '복지로에 로그인한 뒤 복지지갑에서 서비스 신청현황을 열어 온라인으로 신청한 급여를 확인하세요.', 'related': [['/blog/education-benefit-income-threshold-2027.html', '교육급여를 안내받았다면 2027년 가구원 수에 따른 소득기준과 4인 가구의 기준을 살펴보세요.'], ['/blog/housing-benefit-rent-calculation-2027.html', '월세로 사는 1인 가구라면 2027년 주거급여 소득기준과 월세 지원액 계산 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '통신판매업_변경신고_도메인_15일_2026', 'slug': 'online-sales-report-domain-change-2026', 'category': 'business', 'categoryLabel': '사업 세금', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.gov.kr/mw/AA020InfoCappView.do?CappBizCD=11300000007', 'ctaLabel': '정부24 변경신고 민원 보기', 'ctaHeading': '쇼핑몰 도메인을 바꿨다면 무엇을 제출할까요?', 'ctaDescription': '정부24에서 통신판매업 변경신고 접수처와 구비서류를 확인하고, 기존 신고증 원본을 내야 하는 경우를 살펴보세요.', 'related': [['/blog/license-registration-tax-online-store-closure-2027.html', '쇼핑몰 운영을 그만뒀다면 통신판매업 폐업 시점에 따라 다음 해 1월 등록면허세가 어떻게 달라지는지 살펴보세요.'], ['/blog/business-registration-office-relocation-correction-2026.html', '사무실도 다른 구로 옮겼다면 홈택스에서 사업자등록을 정정할 때 필요한 임대차 서류를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속세_배우자공제_실제상속액_0원_2026', 'slug': 'inheritance-spouse-zero-share-deduction-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '상속세 예상액을 계산해 볼까요?', 'ctaDescription': '배우자 실제 상속액에 0원을 입력하면 법정상속분으로 자동 계산하므로 자녀만 상속받은 이 예시는 재현할 수 없습니다.', 'related': [['/blog/inheritance-return-end-of-month-deadline-2026.html', '배우자 재산분할기한을 계산하기 전에 사망한 달의 말일을 기준으로 상속세 신고기한을 먼저 확인하세요.'], ['/blog/inheritance-taxable-scope.html', '보험금과 생전 증여재산 중 상속세를 계산할 때 합산하는 금액의 범위를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '기초연금_신청_65세미만_배우자_금융정보_동의서_2026', 'slug': 'basic-pension-spouse-consent-under-65-2026', 'category': 'other', 'categoryLabel': '지원금', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.bokjiro.go.kr/ssis-tbu/', 'ctaLabel': '복지로 공식 홈페이지 열기', 'ctaHeading': '기초연금 신청 방법을 확인해 보세요', 'ctaDescription': '복지로에서 ‘기초연금’을 검색해 신청 방법과 가정에서 미리 준비할 서류를 살펴보세요.', 'related': [['/blog/basic-pension-couple-reduction-both-eligible-2026.html', '배우자도 기초연금을 받을 때가 되면 각자의 연금액에서 부부감액 20%를 어떻게 빼는지 확인하세요.'], ['/blog/basic-pension-car-value-2026.html', '부부가 보유한 자동차가 있다면 차량가액 4,000만 원과 차령 10년 기준을 어떻게 적용하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '실업급여_배우자_동거_이사_왕복통근_3시간_2026', 'slug': 'unemployment-spouse-relocation-commute-2026', 'category': 'other', 'categoryLabel': '생활 경제', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.work24.go.kr/wp/a/a/0100/ewpIntro.do', 'ctaLabel': '고용24 고용복지+센터 안내 보기', 'ctaHeading': '거주지 관할 고용센터를 찾으시나요?', 'ctaDescription': '거주지 관할 고용센터를 확인하고 수급자격 담당자에게 퇴사 시점과 통근시간을 확인할 자료를 문의하세요.', 'related': [['/blog/unemployment-benefit-180-paid-days-2026.html', '주 5일 근무자의 유급휴일과 무급휴무일을 구분해 피보험단위기간이 180일을 채우는지 계산해 보세요.'], ['/blog/employment-separation-certificate-ten-day-request-2026.html', '퇴사 후 이직확인서를 요청했다면 회사의 발급 기한과 고용센터의 처리기간을 구분해 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_이혼_배우자_기본공제_판정일_2026', 'slug': 'year-end-divorce-spouse-basic-deduction-2026', 'category': 'income', 'categoryLabel': '연말정산', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기', 'ctaHeading': '연말정산 전 근로소득세를 계산해 보세요', 'ctaDescription': '배우자 기본공제 요건을 먼저 확인한 뒤 급여와 공제 정보를 입력해 예상 세액을 살펴보세요.', 'related': [['/blog/parental-leave-spouse-deduction.html', '배우자가 육아휴직을 했다면 비과세 급여를 구분해 총급여 500만 원 기준을 확인하세요.'], ['/blog/foreign-stock-dependent-deduction-2026.html', '배우자가 해외주식을 팔았다면 인적공제 소득 요건을 따질 때 양도소득금액을 어떻게 계산하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/parental-leave-spouse-deduction.html': '잠든 아기를 안고 노트북 옆에서 함께 서류를 읽는 부부와 ‘육아휴직 연말정산’ 문구가 담긴 삽화'}},
    {'file': '재산세_분납_400만원_분할납부_한도_2026', 'slug': 'property-tax-installment-amount-limit-2026', 'category': 'real-estate', 'categoryLabel': '부동산 세금', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#real-estate/property-tax', 'ctaLabel': '주택 재산세 계산기', 'ctaHeading': '우리 집 재산세는 얼마나 나올까요?', 'ctaDescription': '주택 공시가격으로 재산세를 추정해 보세요. 분납 한도를 계산할 때는 이번 납기에 고지된 재산세를 확인하세요.', 'related': [['/blog/property-tax-guide.html', '주택분 재산세가 7월과 9월에 각각 얼마씩 나오는지 연세액 계산 예시로 확인하세요.'], ['/blog/comprehensive-property-tax-installment.html', '종부세를 분납할 때 농어촌특별세까지 포함해 실제로 얼마씩 내는지 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/comprehensive-property-tax-installment.html': '‘종부세 분납’ 문구와 아파트 모형, 동전 더미와 봉투가 있는 그림'}, 'normalizeRelatedAmounts': True},
    {'file': '연말정산_부모님_주소_별거_기본공제_2026', 'slug': 'separate-households-parent-deduction-2026', 'category': 'income', 'categoryLabel': '연말정산', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '어머니 한 분을 추가했을 때 인적공제액을 비교해 보세요', 'ctaDescription': '급여 귀속연도를 2026년으로 맞추고 배우자를 선택하지 않은 채 부양가족 수를 0명에서 1명으로 바꿔 보세요.', 'related': [['/blog/parent-dependent-deduction-pension.html', '어머니 통장에 들어온 국민연금과 2026년 기본공제에 쓰는 연금소득금액의 차이를 계산해 보세요.'], ['/blog/deceased-parent-dependent-deduction-2026.html', '연말 전에 부모님이 돌아가셨다면 어느 날을 기준으로 공제 요건을 확인하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'normalizeRelatedAmounts': True, 'modified': '2027-01-01', 'relatedImageAlt': {'/blog/parent-dependent-deduction-pension.html': '부모님 국민연금 소득과 인적공제 기준을 설명하는 관련 글 표지', '/blog/deceased-parent-dependent-deduction-2026.html': '부모님 인적공제 사망한 해 기준 문구 옆에 달력과 세금 서류, 꽃병'}},
    {'file': '장애인전용_보장성보험_납입영수증_15퍼센트_공제_2026', 'slug': 'disability-insurance-premium-receipt-label-2026', 'category': 'income', 'categoryLabel': '연말정산', 'date': '2026-12-26', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기', 'ctaHeading': '연말정산 예상 세액을 확인하세요', 'ctaDescription': '총급여와 공제 내역을 입력해 연말정산 때 예상되는 근로소득세를 계산해 보세요.', 'related': [['/blog/year-end-tax-disability-deduction-2026.html', '자녀의 장애인공제를 신청할 때 병원에서 발급받은 증명서로 인정받을 수 있는 요건을 확인하세요.'], ['/blog/insurance-premium-tax-credit-100m.html', '맞벌이 부부가 자녀의 보험료를 낸 경우 누가 세액공제를 받을 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False, 'relatedImageAlt': {'/blog/insurance-premium-tax-credit-100m.html': '투명한 유리 우산 방패와 노란 줄자 옆에 ‘보험료 세액공제 100만 원 × 12%’ 문구가 있는 그림'}, 'normalizeRelatedAmounts': True},
    {'file': '육아휴직_분할사용_3회_남은횟수_2026', 'slug': 'parental-leave-three-splits-four-periods-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉으로 월 실수령액 계산하기', 'ctaHeading': '휴직 전후 생활비는 어떻게 계획할까요?', 'ctaDescription': '연봉으로 한 달 내내 정상 근무할 때의 실수령액을 추정해 보세요. 휴직하는 달의 예산은 별도로 확인한 육아휴직급여와 가구의 다른 소득을 기준으로 잡으세요.', 'related': [['/blog/parental-leave-six-plus-six-sequential-2026.html', '부모가 번갈아 6개월과 3개월을 쉬는 사례로 6+6 급여를 각각 몇 개월 동안 받는지 확인하세요.'], ['/blog/parental-leave-health-insurance-2026.html', '복직한 달의 지출을 계획할 때 휴직 중 쌓인 건강보험료를 어떻게 정산하는지 살펴보세요.'], ['/blog/parental-leave-return-reassignment-pay-2026.html', '복직을 앞두고 다른 부서로 발령받았다면 기존 업무와 임금을 어떤 기준으로 비교하는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '임신기_근로시간_단축_7시간근무_퇴근시각_2026', 'slug': 'pregnancy-hours-seven-hour-day-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/salary', 'ctaLabel': '연봉으로 월 실수령액 추정하기', 'ctaHeading': '현재 연봉으로 월 실수령액은 얼마일까요?', 'ctaDescription': '생활비를 계획할 때 현재 연봉을 기준으로 월 실수령액을 추정해 보세요. 임신기 단축 후 근로시간과 퇴근 시각은 위 예시처럼 따로 계산합니다.', 'related': [['/blog/parental-reduced-hours-benefit-2026.html', '출산 후 일주일에 10시간씩 근무를 줄일 계획이라면 육아기 단축 급여 계산 예시를 살펴보세요.'], ['/blog/maternity-leave-pay-first-60-days-2026.html', '출산전후휴가 첫 60일에 회사와 고용보험이 각각 얼마를 지급하는지 확인해 보세요.'], ['/blog/preterm-birth-leave-extension-documents-2026.html', '미숙아 출산으로 휴가를 100일까지 쓰려면 어떤 서류를 언제까지 내야 하는지 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '법정_최고금리_개인간_선이자_실수령액_계산_2026', 'slug': 'private-loan-prepaid-interest-cap-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/loan/calculator.html', 'ctaLabel': '대출금과 상환 방식별 이자 계산하기', 'ctaHeading': '이자를 매달 내면 상환액은 얼마일까요?', 'ctaDescription': '일반 대출의 월별 납입액과 총이자를 비교해 보세요. 선이자의 법정 한도와 원금에 충당할 금액은 위 사례처럼 따로 계산해야 합니다.', 'related': [['/blog/family-loan-promissory-note-gift-tax.html', '부모님께 전세금을 빌렸다면 차용증과 실제 상환 기록을 어떻게 남겨야 하는지 확인해 보세요.'], ['/blog/payment-order-debtor-objection-service-2026.html', '갚을 금액에 다툼이 있는 상황에서 지급명령을 받았다면 이의신청 기한을 송달일부터 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '태아검진시간_정기검진_유급_신청_2026', 'slug': 'prenatal-exam-paid-time-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/salary.html', 'ctaLabel': '연봉으로 월 실수령액 추정하기', 'ctaHeading': '현재 연봉으로 매달 얼마를 받을까요?', 'ctaDescription': '연봉을 입력해 세금과 사회보험료를 뺀 월 실수령액을 추정해 보세요. 검진일에 임금이 깎였는지는 회사의 근태 기록과 급여명세서에서 확인할 수 있습니다.', 'related': [['/blog/pregnancy-hours-seven-hour-day-2026.html', '검진일 외에도 매일 일찍 퇴근하고 싶다면 하루 7시간 근무자의 임신기 단축 사례를 확인하세요.'], ['/blog/maternity-leave-pay-first-60-days-2026.html', '출산전후휴가 첫 60일에 회사와 고용보험이 나눠 지급하는 금액을 계산해 보세요.'], ['/blog/maternity-leave-annual-attendance-2026.html', '출산휴가를 쓴 해에 실제 출근한 날이 줄었다면 연차를 계산할 때 출근율을 어떻게 구하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '증여세_부동산_반환_신고기한_2026', 'slug': 'gift-property-return-filing-deadline-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 예상액 계산하기', 'ctaHeading': '처음 받은 아파트의 증여세는 얼마일까요?', 'ctaDescription': '처음 받은 아파트가 과세 대상이라면 증여재산 평가액과 적용할 공제를 확인해 예상 세액을 계산해 보세요. 반환 시점에 따른 과세 여부는 위 표에서 먼저 확인하세요.', 'related': [['/blog/cash-gift-tax-filing-deadline-2026.html', '현금을 증여받았다면 12월 송금 사례로 신고기한을 계산하고 홈택스 신고 순서를 확인하세요.'], ['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '부모와 조부모에게 이미 받은 재산이 있다면 성년 자녀가 쓸 수 있는 증여재산공제 잔액을 확인하세요.'], ['/blog/gift-with-tenant-deposit-debt-proof-2026.html', '세입자가 있는 아파트라면 전세보증금 반환채무를 자녀가 넘겨받았다는 사실을 어떻게 증명하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연차_시기변경권_업무공백_2026', 'slug': 'annual-leave-timing-change-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '월급과 근무시간으로 시급 계산하기', 'ctaHeading': '급여명세서의 월급을 시급으로 바꾸면 얼마일까요?', 'ctaDescription': '월급과 근무시간을 입력해 시간당 급여를 가늠해 보세요. 연차 날짜를 바꿀 수 있는지는 본문의 업무 공백 사례와 비교해 확인하세요.', 'related': [['/blog/annual-leave-substitution-company-shutdown-2026.html', '회사가 연말 단체휴무일을 내 연차에서 뺀다면 근로자대표와의 서면 합의 요건을 확인하세요.'], ['/blog/unused-annual-leave-promotion-pay-2026.html', '남은 연차를 쓰라는 안내를 받았다면 회사가 언제 어떤 내용을 서면으로 알려야 하는지 살펴보세요.'], ['/blog/annual-leave-monthly-accrual-under-one-year-2026.html', '입사한 지 1년이 안 됐다면 한 달씩 개근해 지금까지 생긴 연차가 며칠인지 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '반품_환불기간_3영업일_지연배상금_2026', 'slug': 'online-return-refund-business-days-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.kca.go.kr/odr/pg/ma/cnsutInfo1.do', 'ctaLabel': '한국소비자원에서 1372 상담 신청 방법 확인하기', 'ctaHeading': '반품이 끝났는데 판매자에게서 답이 없나요?', 'ctaDescription': '주문 내역과 반품 운송장, 판매자에게 환급을 요청한 기록을 준비하세요. 전화나 인터넷으로 소비자 상담을 신청하는 방법을 확인할 수 있습니다.', 'related': [['/blog/domestic-shopping-return-shipping-2026.html', '입금액이 예상보다 적다면 단순변심과 오배송일 때 반품 배송비를 누가 부담하는지 비교해 보세요.'], ['/blog/overseas-return-customs-vat-refund.html', '해외직구 상품을 돌려보냈다면 판매 대금과 별도로 관세와 부가세를 돌려받는 데 필요한 서류를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상가_월세연체_3기_해지_2026', 'slug': 'shop-rent-arrears-three-periods-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-27', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://adrhome.reb.or.kr/adrhome/reb/LO010100/03/10301000000002022101316', 'ctaLabel': '임대차분쟁조정 신청 방법 확인하기', 'ctaHeading': '임대인과 계산한 연체액이 다르다면 어떻게 할까요?', 'ctaDescription': '계약서와 입금 내역을 대조해도 의견이 다르면 임대차분쟁조정위원회에서 조정 절차와 신청 방법을 확인하세요.', 'related': [['/blog/commercial-lease-renewal-ten-years-2026.html', '계약 만료가 가깝다면 갱신을 요구할 수 있는 기간과 임대인에게 통지할 날짜를 확인하세요.'], ['/blog/residential-rent-arrears-two-periods-2026.html', '상가와 별도로 살고 있는 집의 월세도 밀렸다면 주택 임대차에 적용되는 2기 기준을 살펴보세요.'], ['/blog/shop-goodwill-recovery-six-month-window-2026.html', '가게를 옮기면서 새 임차인을 구할 계획이라면 권리금 회수 기회를 보호받는 기간을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '이직_연말정산_전직장_환급_영수증_2026', 'slug': 'year-end-job-change-prior-employer-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세·연말정산 계산기 열기', 'ctaHeading': '두 회사 급여를 합치면 예상 세액은 얼마일까요?', 'ctaDescription': '두 회사의 총급여를 더한 뒤 본인에게 해당하는 공제를 반영해 보세요. 예상 결정세액과 두 회사에서 이미 낸 소득세를 비교하면 정산 방향을 가늠할 수 있습니다.', 'related': [['/blog/mid-year-resignation-tax-settlement.html', '퇴사한 해에 새 직장을 구하지 못했다면 중도퇴사 정산에서 빠진 공제를 언제 신청할 수 있는지 확인하세요.'], ['/blog/dual-job-tax-settlement-2026.html', '두 회사에서 일한 기간이 겹친다면 어느 직장에 급여 자료를 모아야 하는지 살펴보세요.'], ['/blog/year-end-tax-installment-2026.html', '합산 후 세금을 더 내게 됐다면 추가 납부액을 월급에서 나눠 낼 수 있는 기준을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직금_계산_승인_무급병가_평균임금_2026', 'slug': 'severance-approved-sick-leave-average-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/severance.html', 'ctaLabel': '퇴직금 계산기에서 재직일수 확인하기', 'ctaHeading': '퇴직금 계산기에 병가를 어떻게 반영할까요?', 'ctaDescription': '실제 입사일과 퇴사일을 넣어 재직일수를 확인하세요. 병가 제외 일수를 따로 입력할 수 없으니 평균임금은 회사 산정표와 대조하세요.', 'related': [['/blog/severance-calculator-last-working-day-2026.html', '마지막으로 출근한 날과 근로관계가 끝난 날이 다르다면 계산기에 넣을 퇴직일을 확인하세요.'], ['/blog/childcare-leave-severance-service-period-2026.html', '병가 외에 육아휴직도 썼다면 휴직 기간이 근속기간과 평균임금에 각각 어떻게 반영되는지 살펴보세요.'], ['/blog/severance-payment-fourteen-day-agreement-2026.html', '회사에서 다음 월급날에 퇴직금을 주겠다고 했다면 법정 지급기한과 연장 합의 요건을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_의료비_자녀_7세_생일_한도_2026', 'slug': 'child-medical-credit-age-at-year-start-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세·연말정산 계산기 열기', 'ctaHeading': '의료비를 반영하면 연말정산 결과는 어떻게 달라질까요?', 'ctaDescription': '총급여와 공제 내역을 넣어 연말정산 결과를 추정해 보세요. 자녀의 연초 나이에 따라 달라지는 의료비 한도는 회사 정산표에서 따로 확인하세요.', 'related': [['/blog/medical-expense-tax-credit-3-percent.html', '실손보험금과 본인부담상한제 환급금을 받았다면 의료비에서 먼저 뺄 금액을 확인하세요.'], ['/blog/dual-income-year-end-deductions.html', '맞벌이 부부라면 자녀 기본공제를 받은 사람과 병원비를 낸 사람이 다를 때 공제를 어떻게 적용하는지 살펴보세요.'], ['/blog/orthodontics-tax-credit-chewing-disorder-2026.html', '자녀의 병원비에 치아교정비가 포함됐다면 공제받을 수 있는 치료 목적과 필요한 증빙을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/dual-income-year-end-deductions.html': '맞벌이 부부가 아이와 함께 서류를 살펴보는 모습과 계산기 옆에 ‘맞벌이 연말정산’이라고 적힌 그림'}, 'customHtml': False},
    {'file': '근로계약서_첫출근_월급_근로계약_해제_2026', 'slug': 'employment-terms-different-first-day-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세·연말정산 계산기 열기', 'ctaHeading': '기본급과 실수령액을 비교하고 계신가요?', 'ctaDescription': '연간 총급여와 공제 항목을 입력해 근로소득세를 추정해 보세요. 월 기본급은 세금 등을 공제하기 전 금액으로 계약서와 대조하세요.', 'related': [['/blog/employment-contract-signed-no-copy-2026.html', '서명한 계약서가 회사에만 있다면 사본을 요청할 때 확인할 사항을 살펴보세요.'], ['/blog/probation-minimum-wage-six-month-contract-2026.html', '수습이라 급여가 적다는 설명을 들었다면 계약기간에 따른 최저임금 감액 요건을 확인하세요.'], ['/blog/variable-pay-wage-statement-calculation-2026.html', '급여를 이미 받았다면 임금명세서에서 기본급과 수당, 공제 내역을 구분해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {}, 'customHtml': False},
    {'file': '연말정산_표준세액공제_보험료_결정세액_2026', 'slug': 'year-end-standard-credit-special-deductions-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세·연말정산 계산기 열기', 'ctaHeading': '올해 이미 낸 소득세가 얼마인가요?', 'ctaDescription': '총급여와 공제 내역으로 예상 소득세를 계산해 보세요. 표준세액공제와 개별 공제를 적용한 두 가지 결과는 회사 정산표에서 따로 비교하세요.', 'related': [['/blog/insurance-premium-tax-credit-100m.html', '맞벌이 부부 중 누가 보험료를 공제받을 수 있는지 납부자와 피보험자 기준을 확인하세요.'], ['/blog/medical-expense-tax-credit-3-percent.html', '의료비를 추가로 신청하려면 실손보험금을 빼고 총급여의 3%를 넘는 금액부터 계산해 보세요.'], ['/blog/monthly-rent-tax-credit.html', '월세 세액공제액이 큰데 환급액이 적다면 미리 낸 소득세와 결정세액을 대조해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/insurance-premium-tax-credit-100m.html': '방패와 자 옆에 보험료 세액공제 계산식 100만 원 × 12%를 적은 그림', '/blog/medical-expense-tax-credit-3-percent.html': '영수증과 3%가 적힌 투명 블록으로 의료비 세액공제 기준을 보여 주는 그림', '/blog/monthly-rent-tax-credit.html': '보라색 배경에 월세 1년 720만 원을 내고도 환급액이 0원인 이유를 묻는 문구'}, 'customHtml': False},
    {'file': '퇴직연금_DC형_미납_지연이자_14일_2026', 'slug': 'dc-pension-unpaid-after-exit-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/severance.html', 'ctaLabel': '일반 퇴직금 계산기 열기', 'ctaHeading': '일반 퇴직금과 비교하고 싶으신가요?', 'ctaDescription': '평균임금과 근속기간을 기준으로 일반 퇴직금을 계산해 보세요. 이 계산기는 DC형 미납 부담금의 지연이자를 산출하지 않습니다.', 'related': [['/blog/dc-employer-contribution-wages-2026.html', '회사 부담금이 부족해 보인다면 연간 임금총액을 기준으로 최소 납입액부터 계산해 보세요.'], ['/blog/severance-payment-fourteen-day-agreement-2026.html', '일반 퇴직금을 다음 급여일에 준다는 연락을 받았다면 지급기한 연장에 필요한 합의 내용을 확인하세요.'], ['/blog/severance-calculator-last-working-day-2026.html', '정산기한을 세기 전에 마지막 출근일과 퇴직일이 어떻게 다른지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/dc-employer-contribution-wages-2026.html': '남색 배경에 계산기와 동전, ‘퇴직연금 DC형 회사 부담금’ 문구가 있는 그림', '/blog/severance-payment-fourteen-day-agreement-2026.html': '왼쪽에 ‘퇴직금’과 ‘14일 이내?’가 두 줄로 크게 쓰여 있고 오른쪽에 숫자 14가 표시된 탁상달력과 동전이 보이는 그림', '/blog/severance-calculator-last-working-day-2026.html': '짙은 청록색 바탕에 ‘퇴직금 계산기’와 ‘퇴직일 입력’이 적혀 있고 작은 계산기 옆 탁상달력이 12월 31일에서 1월 1일로 넘어가는 그림'}, 'customHtml': False},
    {'file': '전세_묵시적_갱신_4년_계약갱신요구권_2026', 'slug': 'implicit-renewal-request-right-unused-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html', 'ctaLabel': '중개보수 계산기 열기', 'ctaHeading': '새 전셋집으로 이사를 검토하고 계신가요?', 'ctaDescription': '이사할 집의 전세보증금을 입력해 예상 중개보수를 확인하고 이사 예산에 반영해 보세요.', 'related': [['/blog/home-lease-renewal-request-window-2026.html', '이번 전세 만기까지 3개월이 남았다면 갱신을 요구할 수 있는 기간을 확인하세요.'], ['/blog/jeonse-notice-delivery-proof-2026.html', '집주인에게 보낸 내용증명이 반송됐다면 통지가 도달했는지 확인할 자료를 살펴보세요.'], ['/blog/rent-tacit-renewal-tenant-notice-2026.html', '묵시적 갱신 후 이사를 결정했다면 해지 통지 후 3개월을 언제부터 세는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/home-lease-renewal-request-window-2026.html': '짙은 청록색 바탕에 집 모형과 달력, ‘계약갱신청구권 3개월 전에도?’ 문구가 있는 그림', '/blog/jeonse-notice-delivery-proof-2026.html': '왼쪽에 ‘전세금 내용증명’과 ‘반송됐다면?’이 두 줄로 적혀 있고 오른쪽에 큰 흰 편지봉투와 되돌아가는 붉은 화살표, 그 뒤로 아파트가 보이는 그림', '/blog/rent-tacit-renewal-tenant-notice-2026.html': '아파트와 달력, 알림 봉투 옆에 묵시적 갱신 해지 3개월은 언제부터라고 적힌 이미지'}, 'customHtml': False},
    {'file': '상속세_사망전_인출금_추정상속재산_2026', 'slug': 'inheritance-presumption-cash-withdrawals-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '인출액을 정리한 뒤 예상 상속세를 확인해 보세요', 'ctaDescription': '추정상속재산을 반영한 전체 재산가액과 공제 항목을 입력해 예상 세액을 비교해 보세요.', 'related': [['/blog/inherited-account-autopay-restrictions-2026.html', '아버지의 거래 은행을 찾기 전에 금융거래 조회가 자동이체에 어떤 영향을 주는지 확인하세요.'], ['/blog/inheritance-return-end-of-month-deadline-2026.html', '증빙을 모을 시간이 얼마나 남았는지 사망일을 기준으로 신고기한을 계산해 보세요.'], ['/blog/inheritance-taxable-scope.html', '통장 밖에 있는 보험금과 생전에 증여한 재산은 어떤 경우에 더하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/inherited-account-autopay-restrictions-2026.html': '짙은 남색과 청록색 배경에 은행 통장과 주황색 일시정지 기호를 그린 ‘상속인 조회 자동이체는?’ 그림', '/blog/inheritance-return-end-of-month-deadline-2026.html': '짙은 자주색 배경에 ‘상속세 신고 언제까지?’라는 문구와 탁상 달력, 모래시계, 만년필이 보이는 그림', '/blog/inheritance-taxable-scope.html': '상속세 과세 대상 범위와 본래·간주·추정 상속재산, 사전증여 합산을 설명하는 그림'}, 'customHtml': False},
    {'file': '할부_철회권_계약서_배송일_7일_2026', 'slug': 'installment-withdrawal-delivery-date-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.easylaw.go.kr/CSP/csp1/lifeLawDetail/getLifeLawDetail.do?csmfldClsfSeq=&csmfldSeq=669', 'ctaLabel': '생활법령에서 내용증명 발송 방법 보기', 'ctaHeading': '철회 의사를 어떻게 증명할까요?', 'ctaDescription': '찾기 쉬운 생활법령정보의 소비자분쟁해결 안내에서 판매자와 카드사에 통지하는 방법과 내용증명 작성 요령을 확인하세요.', 'related': [['/blog/credit-card-installment-payment-dispute-2026.html', '할부로 등록한 헬스장이 문을 닫았다면 남은 할부금 중 얼마를 거절할 수 있는지 계산해 보세요.'], ['/blog/online-return-refund-business-days-2026.html', '온라인 쇼핑몰에서 반품을 받았다면 환불 기한인 3영업일을 언제부터 세는지 확인하세요.'], ['/blog/domestic-shopping-return-shipping-2026.html', '온라인 주문을 취소할 때 단순 변심과 오배송에 따라 반품 배송비를 누가 내는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/credit-card-installment-payment-dispute-2026.html': '카드와 영수증, 작은 아령 옆에 카드 할부 항변권이라고 적힌 이미지', '/blog/online-return-refund-business-days-2026.html': '남색 바탕에 반품 상자와 달력, ‘금요일 도착 환불은 언제?’ 문구를 배치한 그림', '/blog/domestic-shopping-return-shipping-2026.html': '왼쪽에 ‘반품 배송비’와 ‘누가 낼까?’ 문구가 있고 오른쪽에 열린 택배 상자와 운동화, 반품 화살표가 있는 그림'}, 'customHtml': False},
    {'file': '재산세_과세기준일_주택매매_고지서_2026', 'slug': 'property-tax-june-ownership-sale-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/property-tax.html', 'ctaLabel': '재산세 계산기에서 예상 세액 확인하기', 'ctaHeading': '올해 주택분 재산세는 얼마일까요?', 'ctaDescription': '납세의무자를 확인했다면 주택 공시가격을 기준으로 예상 세액을 계산하고 고지서의 주택분과 비교해 보세요.', 'related': [['/blog/property-tax-guide.html', '7월에 낸 집의 재산세가 9월에 또 나왔다면 두 고지서의 금액을 합쳐 보는 이유를 확인하세요.'], ['/blog/home-acquisition-tax-before-registration-2026.html', '잔금을 치른 뒤 곧바로 등기를 신청할 때 취득세를 언제까지 내야 하는지 알아보세요.'], ['/blog/property-tax-installment-amount-limit-2026.html', '주택분 재산세가 한 번에 내기 부담스럽다면 이번에 낼 최소 금액과 나중에 낼 금액을 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/property-tax-guide.html': '주택분 재산세의 7월과 9월 납부 기간을 설명하는 글의 대표 그림', '/blog/home-acquisition-tax-before-registration-2026.html': '짙은 남색 배경에 아파트와 탁상 달력, ‘취득세 납부기한’, ‘등기 접수일까지?’ 문구', '/blog/property-tax-installment-amount-limit-2026.html': '진한 청록색 배경에 주택 모형과 고지서가 있고 ‘재산세 분납’, ‘400만 원이면?’이라고 적힌 그림'}, 'customHtml': False},
    {'file': '유급_수유시간_복직_단축근무_하루두번_2026', 'slug': 'paid-nursing-breaks-at-work-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/salary.html', 'ctaLabel': '월급 실수령액 계산기 열기', 'ctaHeading': '복직 후 월급에서 실제로 얼마를 받을까요?', 'ctaDescription': '수유시간에 별도 수당을 더하지 않고 회사와 정한 세전 월급을 입력해 세금과 보험료를 뺀 예상 금액을 확인하세요.', 'related': [['/blog/parental-reduced-hours-benefit-2026.html', '복직하며 주 40시간에서 30시간으로 줄였다면 회사 월급과 고용보험 단축 급여를 나눠 계산해 보세요.'], ['/blog/parental-leave-return-reassignment-pay-2026.html', '복직 후 다른 부서로 발령받았다면 월급 외에 업무 내용과 책임이 어떻게 달라졌는지 살펴보세요.'], ['/blog/late-clock-in-childcare-2026.html', '등원 때문에 출근을 늦추고 싶다면 육아기 10시 출근제와 법정 근로시간 단축의 차이를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/parental-reduced-hours-benefit-2026.html': '시계와 급여 봉투 옆에 주 10시간 단축 급여는 얼마라고 적은 이미지', '/blog/parental-leave-return-reassignment-pay-2026.html': '짙은 보라색 바탕에 ‘육아휴직 복직’ 문구와 노란 서류 가방, 곰인형, 서로 다른 방향을 가리키는 화살표 두 개가 보이는 그림', '/blog/late-clock-in-childcare-2026.html': '오전 10시를 가리키는 시계와 가방 옆에 ‘육아기 10시 출근제, 주 30시간도 가능?’이라고 적힌 이미지'}, 'customHtml': False},
    {'file': '상가_월세_인상_환산보증금_5퍼센트_2026', 'slug': 'store-rent-cap-converted-deposit-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html', 'ctaLabel': '상가 이전 중개보수 계산하기', 'ctaHeading': '점포를 옮길 때 중개보수는 얼마일까요?', 'ctaDescription': '새 상가의 보증금과 월세를 입력해 이전할 때 드는 중개보수를 계산해 보세요.', 'related': [['/blog/commercial-lease-renewal-ten-years-2026.html', '임대인이 갱신을 거절했다면 최초 계약일부터 10년을 세는 방법과 통지 기한을 확인하세요.'], ['/blog/shop-rent-arrears-three-periods-2026.html', '월세를 일부만 낸 달이 있다면 계약 해지 기준인 3기분을 계산해 보세요.'], ['/blog/shop-goodwill-recovery-six-month-window-2026.html', '점포를 넘길 계획이라면 계약 종료 전 6개월 동안 권리금 회수 기회를 지키는 방법을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/commercial-lease-renewal-ten-years-2026.html': '가게 모형과 계약서 위 열쇠 옆에 상가 계약갱신 10년 기준이라고 적힌 이미지', '/blog/shop-rent-arrears-three-periods-2026.html': '상가 건물과 달력 옆에 ‘상가 월세 3기 연체?’라고 적은 그림', '/blog/shop-goodwill-recovery-six-month-window-2026.html': '왼쪽에 ‘상가 권리금’과 ‘만료 전 6개월’이 두 줄로 적혀 있고 오른쪽에 줄무늬 차양을 단 카페와 금색 열쇠가 그려진 그림'}, 'customHtml': False},
    {'file': '보험금_증여세_만기보험금_부모_보험료_분담_2026', 'slug': 'maturity-insurance-premium-parent-gift-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/gift.html', 'ctaLabel': '증여세 예상액 계산하기', 'ctaHeading': '만기보험금 중 증여받은 몫에 세금이 얼마나 붙을까요?', 'ctaDescription': '위 사례라면 증여재산가액에 6천만 원을 입력하고, 성년 자녀가 부모에게 받을 때의 공제를 적용해 예상 세액을 확인하세요.', 'related': [['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '조부모에게 받은 돈이 있다면 이번 보험금에 쓸 수 있는 직계존속 공제액을 계산해 보세요.'], ['/blog/cash-gift-tax-filing-deadline-2026.html', '보험료를 낼 현금을 먼저 받았다면 그 돈을 받은 달을 기준으로 신고기한을 짚어 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/gift-deduction-grandparent-parent-shared-limit-2026.html': '색이 다른 봉투 두 개와 원화 금화 옆에 ‘부모·조부모’, ‘합쳐서 얼마?’라고 적힌 그림', '/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림'}, 'customHtml': False},
    {'file': '월세_인상_초과차임_반환청구_2026', 'slug': 'residential-excess-rent-paid-return-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html', 'ctaLabel': '주택 중개보수 계산하기', 'ctaHeading': '이사를 계획한다면 새집의 중개보수는 얼마일까요?', 'ctaDescription': '새로 계약할 주택의 보증금과 월세를 입력해 예상 중개보수를 이사 예산에 반영해 보세요.', 'related': [['/blog/residential-rent-raise-one-year-rule-2026.html', '월세를 올린 뒤 반년 만에 다시 증액을 요구받았다면 1년 제한을 어느 날부터 계산하는지 확인하세요.'], ['/blog/home-lease-renewal-request-window-2026.html', '갱신을 요청한 날짜가 법정 기간에 드는지 계약 만료일을 기준으로 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/residential-rent-raise-one-year-rule-2026.html': '남색 배경에 노란 지붕의 모형 집과 탁상달력, 열쇠가 놓여 있고 ‘월세 인상’과 ‘반년 만에 또?’가 두 줄로 적힌 그림', '/blog/home-lease-renewal-request-window-2026.html': '짙은 청록색 바탕에 집 모형과 달력, ‘계약갱신청구권 3개월 전에도?’ 문구가 있는 그림'}, 'customHtml': False},
    {'file': '전세보증금_반환_수령거절_변제공탁_2026', 'slug': 'lease-deposit-creditor-refusal-tender-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-28', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/real-estate/commission.html', 'ctaLabel': '주택 중개보수 계산하기', 'ctaHeading': '다음 세입자와 새로 계약할 때 중개보수는 얼마일까요?', 'ctaDescription': '새 임대차계약의 보증금과 월세로 예상 중개보수를 계산해 기존 세입자에게 돌려줄 돈과 따로 준비하세요.', 'related': [['/blog/jeonse-notice-delivery-proof-2026.html', '보증금을 받아 달라고 보낸 우편이 되돌아왔다면 발송 내역과 배달 결과가 각각 무엇을 보여 주는지 확인하세요.'], ['/blog/lease-deposit-payment-order-objection-2026.html', '보증금 분쟁으로 지급명령에 이의가 제기됐다면 소송이 어떻게 이어지고 어떤 서류를 확인할지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/jeonse-notice-delivery-proof-2026.html': '왼쪽에 ‘전세금 내용증명’과 ‘반송됐다면?’이 두 줄로 적혀 있고 오른쪽에 큰 흰 편지봉투와 되돌아가는 붉은 화살표, 그 뒤로 아파트가 보이는 그림', '/blog/lease-deposit-payment-order-objection-2026.html': '짙은 청록색 배경에 봉투에서 나온 법원 서류와 집 모형이 놓여 있고 ‘지급명령’과 ‘이의가 오면?’이 두 줄로 적힌 그림'}, 'customHtml': False},
    {'file': '의료비_세액공제_약국_감기약_영양제_영수증_2026', 'slug': 'medical-deduction-drugstore-mixed-receipt-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '약값을 더하면 의료비 세액공제액은 얼마일까요?', 'ctaDescription': '총급여와 약값을 포함한 연간 의료비를 입력해 보세요. 일반 의료비에 총급여의 3% 기준과 공제율 15%를 적용한 간이 계산입니다.', 'related': [['/blog/medical-expense-tax-credit-3-percent.html', '실손보험금을 받았다면 연간 의료비에서 얼마를 빼고 총급여의 3%와 비교하는지 예시로 확인하세요.'], ['/blog/orthodontics-tax-credit-chewing-disorder-2026.html', '치아교정비를 지출했다면 치료 목적을 어떻게 확인하고 어떤 서류를 준비할지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '신용카드_소득공제_동생_형제자매_합산_2026', 'slug': 'card-deduction-sibling-basic-dependent-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '동생을 부양가족에 넣으면 인적공제액은 얼마일까요?', 'ctaDescription': '귀속연도를 2026년으로 선택하고 연간 총급여와 부양가족 수를 입력해 인적공제액을 비교하세요. 카드 사용액은 본문 예시로 따로 계산하세요.', 'related': [['/blog/credit-card-deduction-25-percent.html', '신용카드와 체크카드를 함께 썼다면 총급여의 25%를 어떤 사용분에서 먼저 빼는지 확인하세요.'], ['/blog/dependent-child-two-part-time-jobs-2026.html', '아르바이트를 한 자녀의 총급여가 500만 원일 때와 510만 원일 때 부양가족 소득 요건을 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연말정산_장애인공제_치유일_전날_판정_2026', 'slug': 'disability-deduction-recovery-date-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '올해 총급여로 근로소득세를 계산해 볼까요?', 'ctaDescription': '2026년 귀속분을 선택하고 연간 총급여를 입력해 예상 세액을 살펴보세요. 계산기는 장애인공제 판정일을 자동으로 확인할 수 없으니 치유일 전날의 요건은 따로 확인하세요.', 'related': [['/blog/year-end-tax-disability-deduction-2026.html', '치유일 전날의 장애 상태를 병원에서 발급한 장애인증명서로 증명하려면 어떤 요건을 갖춰야 하는지 살펴보세요.'], ['/blog/foreign-stock-dependent-deduction-2026.html', '부양가족이 치유 후 해외주식을 팔았다면 양도소득을 연간 소득금액에 어떻게 반영하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '퇴직연금_담보대출_전세보증금_적립금_절반_2026', 'slug': 'pension-collateral-rental-deposit-half-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/loan/calculator.html', 'ctaLabel': '대출금 상환 계산기 열기', 'ctaHeading': '전세 잔금을 빌리면 매달 얼마씩 갚을까요?', 'ctaDescription': '금융회사에서 안내받은 대출금과 금리, 기간을 넣고 상환 방식에 따라 매달 낼 돈을 비교해 보세요.', 'related': [['/blog/severance-interim-payment-jeonse-deposit-2026.html', '회사에서 퇴직금 제도를 운영한다면 전세보증금을 마련할 때 중간정산을 신청할 수 있는 기한을 확인하세요.'], ['/blog/dc-employer-contribution-wages-2026.html', 'DC형에 가입했다면 연간 임금을 기준으로 회사가 납입해야 하는 최소 부담금을 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '청소년_알바_근로계약_부모님_동의_임금청구_2026', 'slug': 'teen-part-time-wage-claim-parent-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/hourly-wage.html', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '내 시급으로 한 주 기본급을 계산해 볼까요?', 'ctaDescription': '시급 1만 2천 원, 하루 근무시간 3시간, 주 근무일 4일을 입력해 보세요. 예상 기본급을 같은 기간의 임금명세서와 비교할 수 있습니다.', 'related': [['/blog/employment-contract-signed-no-copy-2026.html', '계약서에 서명만 하고 돌아왔다면 본인이 보관할 서류를 사업주에게 어떻게 요청할지 확인하세요.'], ['/blog/variable-pay-wage-statement-calculation-2026.html', '첫 급여 명세서에 입금액만 적혀 있다면 근로시간에 따라 달라지는 임금의 계산 방법과 공제 내역을 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '증여세_비거주자_국내아파트_부모_연대납부_2026', 'slug': 'gift-tax-nonresident-joint-liability-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/gift.html', 'ctaLabel': '증여세 계산기 열기', 'ctaHeading': '증여세 계산에서 공제액을 확인하셨나요?', 'ctaDescription': '계산기에서 세율별 예상 세액을 살펴보세요. 성년 자녀 공제 5천만 원을 반영한 결과는 비거주 자녀의 신고에 사용할 수 없습니다.', 'related': [['/blog/gift-property-return-filing-deadline-2026.html', '아파트를 부모에게 돌려줄 계획이라면 반환 시점에 따라 처음 받은 증여와 반환에 각각 어떤 세금이 붙는지 확인하세요.'], ['/blog/gift-tax-installments-second-payment-2026.html', '한 번에 납부하기 어렵다면 증여세가 1,600만 원일 때 두 번째로 낼 수 있는 금액과 납부기한을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속순위_아들_선사망_며느리_손주_대습상속_2026', 'slug': 'inheritance-order-predeceased-child-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '상속재산 7억 원의 예상 상속세는 얼마일까요?', 'ctaDescription': '상속세 계산기에는 이 사례의 대습상속분을 나누는 기능이 없습니다. 재산과 채무, 공제 항목을 입력해 예상 세액을 확인하세요.', 'related': [['/blog/inheritance-renunciation-limited-acceptance-period-2026.html', '상속인이 된 사실을 뒤늦게 알았다면 상속포기와 한정승인 기한을 어느 날부터 계산하는지 살펴보세요.'], ['/blog/inherited-account-autopay-restrictions-2026.html', '고인의 계좌에서 공과금이 빠져나간다면 금융거래 조회를 신청할 때 자동이체에 어떤 영향이 있는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '유언장_작성방법_인쇄본_자필증서_서명_날인_2026', 'slug': 'handwritten-will-typed-text-signature-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/inheritance.html', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '남길 재산을 기준으로 예상 상속세를 알아볼까요?', 'ctaDescription': '재산과 채무, 공제 항목을 입력해 예상 상속세를 확인하세요. 계산기로 유언의 효력이나 상속인별 지분을 판단할 수는 없습니다.', 'related': [['/blog/inheritance-order-predeceased-child-2026.html', '자녀가 부모보다 먼저 세상을 떠났다면 며느리와 손주가 법정상속분을 어떻게 나누는지 확인하세요.'], ['/blog/inheritance-renunciation-limited-acceptance-period-2026.html', '상속재산에 채무가 있다면 상속포기와 한정승인의 기한을 언제부터 계산하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '임산부_야간근무_임신_청구_근로자대표_인가_2026', 'slug': 'pregnant-night-shift-approval-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/hourly-wage.html', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '야간에 일한 시간의 예상 수당이 궁금하다면', 'ctaDescription': '시급과 실제 야간근로시간을 기준으로 예상 수당을 계산해 보세요. 야간근로 인가 여부는 회사에 별도로 확인하세요.', 'related': [['/blog/pregnancy-hours-seven-hour-day-2026.html', '하루 7시간 일하는 임신 근로자의 근로시간을 단축하면 퇴근 시각이 어떻게 바뀌는지 살펴보세요.'], ['/blog/night-work-break-pay-2026.html', '밤 10시부터 아침 6시 사이에 1시간을 쉬었다면 수당을 계산할 때 어떤 시간을 빼는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '상속재산분할_등기후_재분할_증여세_신고기한_2026', 'slug': 'estate-redistribution-after-registration-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/inherit/gift.html', 'ctaLabel': '증여세 계산기 열기', 'ctaHeading': '초과한 지분을 증여로 본다면 예상 세액은 얼마일까요?', 'ctaDescription': '증여에 해당하는지 먼저 확인한 뒤 형제 관계와 증여재산 가액을 입력해 예상 세액을 비교하세요. 계산기로 재분할 예외를 판정할 수는 없습니다.', 'related': [['/blog/inheritance-return-end-of-month-deadline-2026.html', '사망일이 월초라면 상속세 신고기한을 어느 날부터 계산하는지 달력 예시로 확인하세요.'], ['/blog/inheritance-order-predeceased-child-2026.html', '자녀가 부모보다 먼저 사망했다면 분할 협의에 참여할 가족과 각자의 상속분을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '청약철회_거절_포장_훼손_내용_확인_2026', 'slug': 'online-withdrawal-opened-package-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/blog/domestic-shopping-return-shipping-2026.html#return-estimate', 'ctaLabel': '반품 예상 환급액 계산하기', 'ctaHeading': '반품 사유에 따라 얼마를 돌려받을까?', 'ctaDescription': '상품가와 회수비를 입력해 단순변심과 오배송일 때의 예상 환급액을 비교해 보세요. 최초 배송비 정산은 별도로 확인하세요.', 'related': [['/blog/domestic-shopping-return-shipping-2026.html', '무료배송으로 받은 상품을 반품할 때 최초 배송비와 회수비를 어떻게 구분하는지 살펴보세요.'], ['/blog/online-return-refund-business-days-2026.html', '택배를 수거한 날과 판매자가 돌려받은 날이 다를 때 환불 기한을 언제부터 세는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전대차계약_전차인_월세_선납_집주인_청구일_2026', 'slug': 'sublease-rent-direct-landlord-obligation-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/precInfoP.do?precSeq=199734', 'ctaLabel': '대법원 2018다200518 판결문 읽기', 'ctaHeading': '미리 낸 월세로 집주인에게 대항할 수 있는 때는 언제일까요?', 'ctaDescription': '판결요지 첫 항목에서 두 계약에 따른 의무의 범위를, 세 번째 항목에서 집주인이 청구하기 전에 약정일이 온 경우를 확인하세요.', 'related': [['/blog/tenant-sublease-consent-room-exception-2026.html', '집 전체가 아니라 방 한 칸만 빌렸다면 민법상 건물의 소부분에 해당하는지 판단할 때 살펴볼 사정을 확인하세요.'], ['/blog/residential-rent-arrears-two-periods-2026.html', '집주인이 연체를 이유로 계약 해지까지 언급했다면 월세를 일부씩 낸 경우 두 기분의 연체액을 어떻게 계산하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '보증인_카톡_서면_일부변제_보증효력_2026', 'slug': 'guarantee-chat-message-written-form-2026', 'category': 'other', 'categoryLabel': '생활 금융', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&datClsCd=010102&joNo=042802&lsNm=%EB%AF%BC%EB%B2%95&mode=10', 'ctaLabel': '민법 제428조의2 원문 읽기', 'ctaHeading': '카톡으로 보증을 약속하고 일부를 갚았다면 어떤 조항을 볼까요?', 'ctaDescription': '제1항에서 보증에 필요한 서면 요건을, 제2항에서 불리한 변경의 요건을, 제3항에서 이미 갚은 금액에 대한 제한을 확인하세요.', 'related': [['/blog/payment-order-debtor-objection-service-2026.html', '보증금액을 청구하는 지급명령을 받았다면 송달일을 기준으로 이의신청 기간을 계산해 보세요.'], ['/blog/family-loan-promissory-note-gift-tax.html', '가족에게 빌린 전세금이라면 차용증과 실제 상환 기록을 어떻게 남겨야 하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '계약금_반환_중도금_전_단순변심_이행착수_2026', 'slug': 'contract-earnest-money-before-performance-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&datClsCd=010102&joNo=056500&lsNm=%EB%AF%BC%EB%B2%95&mode=10', 'ctaLabel': '민법 제565조 해약금 조문 읽기', 'ctaHeading': '계약금을 포기하고 해제할 수 있는 시점은 언제까지일까요?', 'ctaDescription': '제1항에서 다른 약정이 있는 경우와 이행 착수에 관한 문구를 찾고 계약금을 준 사람과 받은 사람이 각각 무엇을 해야 하는지 비교하세요.', 'related': [['/blog/cancelled-home-sale-report-deadline-2026.html', '이미 실거래 신고를 마친 집이라면 매매계약을 해제한 뒤 누가 언제까지 신고해야 하는지 확인하세요.'], ['/blog/real-estate-double-deposit-compensation-tax.html', '매도인이 계약금의 두 배를 지급했다면 돌려받은 원금과 추가로 받은 금액의 세금 처리를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '전세집_수리비_누수_필요비_상환청구_2026', 'slug': 'tenant-emergency-repair-expense-2026', 'category': 'real-estate', 'categoryLabel': '부동산', 'date': '2026-12-29', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://www.law.go.kr/LSW/lsLinkProc.do?chrClsCd=010202&datClsCd=010102&joNo=062600&lsNm=%EB%AF%BC%EB%B2%95&mode=10', 'ctaLabel': '민법 제626조 임차인의 상환청구권 읽기', 'ctaHeading': '먼저 낸 수리비를 언제 돌려달라고 할 수 있을까요?', 'ctaDescription': '제1항에서 필요비를 청구할 수 있는 때를 확인하고 제2항에서 유익비를 돌려받기 위한 조건을 살펴보세요.', 'related': [['/blog/personal-liability-insurance-water-leak-2026.html', '아랫집 천장까지 젖었다면 아랫집 피해와 우리 집 누수 수리비에 보험이 각각 어떻게 적용되는지 확인하세요.'], ['/blog/long-term-repair-reserve-refund.html', '관리비에 포함된 장기수선충당금을 대신 냈다면 이사 전에 납부확인서를 받아 정산하는 방법을 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'customHtml': False},
    {'file': '연금저축_세액공제_ISA_만기금_전환_추가한도_2026', 'slug': 'isa-maturity-pension-extra-limit-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/pension-saving.html', 'ctaLabel': '연금저축·IRP 공제 계산기 열기', 'ctaHeading': 'ISA 전환 전 일반 한도는 얼마나 남았을까요?', 'ctaDescription': '2026년을 선택해 전환 전 일반 한도의 공제액을 추정해 보세요. 본문은 국세만, 계산기는 지방소득세까지 포함해 표시합니다. ISA 추가 한도와 최종 환급액은 계산하지 않습니다.', 'related': [['/blog/isa-maturity-renewal-rejoin.html', 'ISA 계약 만료를 앞두고 연장할지 해지 후 재가입할지 고민된다면 의무가입기간과 세금 차이를 비교해 보세요.'], ['/blog/pension-loss-tax-credit.html', '연금저축에서 손실이 났다면 납입액과 평가잔액 중 어느 금액으로 공제액을 계산하는지 확인하세요.'], ['/blog/pension-savings-withdrawal-tax.html', '전환한 자금을 나중에 찾을 때 공제받은 원금과 공제받지 않은 원금의 과세 방식이 어떻게 다른지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/pension-loss-tax-credit.html': '붉은 하락 그래프와 남색 돼지저금통, 금화 옆에 ‘연금계좌 손실 세액공제는?’이라고 적힌 그림', '/blog/pension-savings-withdrawal-tax.html': '여성이 탁자에서 초록색 책을 읽는 모습 옆에 ‘연금저축 해지 세금’이라고 적힌 그림'}, 'customHtml': False},
    {'file': '교육비_세액공제_수학여행_현장체험학습비_한도_2026', 'slug': 'school-field-trip-student-limit-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '한도를 적용한 교육비로 소득세가 얼마나 줄어들까요?', 'ctaDescription': '‘교육비 지출’ 칸은 입력액에 15%를 곱합니다. 학생별 한도를 직접 적용한 뒤 공제 대상 지출액만 입력하세요. 한 자녀의 두 행사비만 계산할 때는 30만 원을 넣습니다.', 'related': [['/blog/school-uniform-tax-credit-2026.html', '교복과 체육복을 함께 샀다면 구입비 중 얼마를 자녀의 일반 교육비에 더할 수 있는지 확인하세요.'], ['/blog/csat-application-fee-tax-credit-2026.html', '고등학생 자녀의 수능 응시료와 대학 전형료를 냈다면 두 비용을 합쳐 세액공제액을 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/school-uniform-tax-credit-2026.html': '남색 교복과 영수증 옆에 교복비 연말정산 50만 원 한도를 표시한 이미지', '/blog/csat-application-fee-tax-credit-2026.html': '수능 원서비 세액공제 문구 옆에 놓인 접수 영수증, 연필과 계산기'}, 'customHtml': False},
    {'file': '최저임금_현금식대_구내식당_산입_2026', 'slug': 'minimum-wage-meal-cash-kind-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/hourly-wage.html', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '주휴수당을 포함한 2027년 주급을 확인해 보세요', 'ctaDescription': '시급 10,700원을 직접 입력하고 하루 8시간, 주 5일, 주휴수당 포함으로 설정하세요. 주급만 참고하고 월급은 고시 기준 209시간으로 비교하세요.', 'related': [['/blog/tax-exempt-meal-allowance-2026.html', '현금 식대 중 얼마까지 근로소득세를 내지 않는지, 회사에서 식사도 제공하면 어떻게 달라지는지 확인해 보세요.'], ['/blog/variable-pay-wage-statement-calculation-2026.html', '실수령액만으로 급여 내역을 알기 어렵다면 명세서에서 수당별 금액과 계산 방법을 찾는 법을 살펴보세요.'], ['/blog/minimum-wage-monthly-pay-2027.html', '주 40시간에 유급 주휴시간을 더해 2027년 최저시급을 월급으로 환산하는 과정을 확인해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/tax-exempt-meal-allowance-2026.html': '구내식당 식판과 계산기 옆에 ‘식대 비과세, 월 20만 원 한도’라고 적힌 안내 이미지', '/blog/variable-pay-wage-statement-calculation-2026.html': '왼쪽에 ‘임금명세서’와 ‘입금액만?’이 두 줄로 적혀 있고 오른쪽에 급여 내역이 적힌 종이와 돋보기, 작은 시계가 있는 입체 그림', '/blog/minimum-wage-monthly-pay-2027.html': '2027 최저시급 10,700원 문구 옆에 놓인 시계와 급여명세서, 계산기'}, 'customHtml': False, 'modified': '2027-01-01'},
    {'file': '근로소득공제_두회사_총급여_영수증_합산_2026', 'slug': 'earned-income-deduction-dual-payroll-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/income/employment.html', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '두 회사의 연간 총급여로 공제액을 확인해 보세요', 'ctaDescription': '연간 총급여를 입력해 근로소득공제와 근로소득금액을 합산 영수증과 비교해 보세요. 계산 결과는 추정치입니다.', 'related': [['/blog/dual-job-tax-settlement-2026.html', '두 회사의 급여를 연말정산 때 합산하지 못했다면 5월 신고가 필요한 경우를 확인하세요.'], ['/blog/income-certificate-receipts-vs-income-2026.html', '소득금액증명원에 적힌 수입금액과 소득금액이 영수증의 어느 항목과 연결되는지 살펴보세요.'], ['/blog/year-end-job-change-prior-employer-2026.html', '이직으로 영수증이 두 장이라면 퇴사 때 환급받은 뒤에도 전 직장 서류를 제출하는 이유를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/dual-job-tax-settlement-2026.html': '급여 명세서 두 장과 계산기 옆에 투잡 연말정산 두 급여 합산이라고 적은 이미지', '/blog/income-certificate-receipts-vs-income-2026.html': '파란 배경에 ‘수입금액 소득금액’ 문구와 클립보드에 끼운 증명서, 계산기, 원화 동전이 놓인 그림', '/blog/year-end-job-change-prior-employer-2026.html': '두 회사 건물과 급여 서류 옆에 ‘이직 연말정산 환급받았는데?’라고 적은 그림'}, 'customHtml': False},
    {'file': '손주_증여세_세대생략_할증_산출세액_2026', 'slug': 'gift-skip-generation-surcharge-base-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기 열기', 'ctaHeading': '손주가 받는 금액으로 기본 세액을 추정해 보세요', 'ctaDescription': '증여액과 공제 조건을 입력해 기본 세액을 추정하고, 세대생략 할증 여부와 금액은 별도로 확인하세요.', 'related': [['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '부모에게 먼저 증여받은 손주라면 조부모에게 받을 때 공제 한도가 얼마나 남는지 계산해 보세요.'], ['/blog/cash-gift-tax-filing-deadline-2026.html', '손주에게 12월에 현금을 보냈다면 증여일을 기준으로 신고와 납부 기한을 확인하세요.'], ['/blog/gift-tax-installments-second-payment-2026.html', '증여세를 나누어 내려면 납부할 세액이 1,600만 원인 사례로 두 번째 납부 한도를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/gift-deduction-grandparent-parent-shared-limit-2026.html': '색이 다른 봉투 두 개와 원화 금화 옆에 ‘부모·조부모’, ‘합쳐서 얼마?’라고 적힌 그림', '/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림', '/blog/gift-tax-installments-second-payment-2026.html': '짙은 남색 배경에 ‘증여세’와 ‘분납 한도’ 문구, 코랄색 리본이 달린 민트색 선물 상자와 높이가 다른 두 금화 더미'}, 'customHtml': False},
    {'file': '주52시간_계산_호출_대기시간_지휘감독_2026', 'slug': 'weekly-hours-supervised-wait-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기 열기', 'ctaHeading': '시급과 근무시간으로 기본급을 추정해 보세요', 'ctaDescription': '근로시간을 확인한 뒤 시급을 입력해 기본급을 추정해 보세요. 계산기는 대기시간의 근로시간 해당 여부를 자동으로 판단하지 않습니다.', 'related': [['/blog/overtime-daily-eight-below-weekly-forty-2026.html', '한 주에 33시간 일했지만 하루 9시간 근무한 날이 있다면 연장근로수당을 어떻게 계산하는지 확인하세요.'], ['/blog/night-work-break-pay-2026.html', '밤 10시부터 다음 날 아침 6시 사이에 근무했다면 휴게시간을 빼고 야간수당을 계산해 보세요.'], ['/blog/four-hour-shift-break-opt-out-2026.html', '하루에 정확히 4시간 일한다면 휴게시간을 쓰지 않겠다고 직접 요청할 때 적용되는 예외를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/overtime-daily-eight-below-weekly-forty-2026.html': '탁상시계와 급여 봉투 옆에 적힌 ‘주 33시간’, ‘연장수당은?’ 문구', '/blog/night-work-break-pay-2026.html': '짙은 남색 배경에 노란 초승달과 탁상시계를 그린 ‘야간수당 7시간? 8시간?’ 그림', '/blog/four-hour-shift-break-opt-out-2026.html': '탁상시계와 커피잔 왼쪽에 적힌 ‘4시간 근무, 30분 휴게?’'}, 'customHtml': False},
    {'file': '차용증_일부상환_변제충당_남은원금_2026', 'slug': 'partial-repayment-expense-interest-principal-2026', 'category': 'loan', 'categoryLabel': '대출', 'date': '2026-12-30', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출 계산기 열기', 'ctaHeading': '월 상환액과 이자를 비교해 보세요', 'ctaDescription': '남은 원금과 금리, 상환 기간을 입력해 월 상환액과 이자를 비교해 보세요. 계산기는 이미 갚은 돈의 변제충당 순서를 자동으로 판단하지 않습니다.', 'related': [['/blog/private-loan-prepaid-interest-cap-2026.html', '선이자를 떼고 돈을 받았다면 실제로 받은 금액을 기준으로 법정 최고금리를 넘는지 확인해 보세요.'], ['/blog/family-loan-promissory-note-gift-tax.html', '부모님께 전세금을 빌렸다면 증여세와 관련해 차용증과 상환 증빙을 어떻게 남길지 살펴보세요.'], ['/blog/payment-order-debtor-objection-service-2026.html', '갚은 돈이 빠진 지급명령을 받았다면 송달일부터 이의신청 기간을 어떻게 계산하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/private-loan-prepaid-interest-cap-2026.html': '현금 봉투와 동전 옆에 ‘선이자 떼면 얼마 갚지?’라고 적힌 남색 배경의 그림', '/blog/family-loan-promissory-note-gift-tax.html': '가족 간 대출 문구와 아버지가 아들에게 열쇠를 건네는 모습, 계약서와 아파트가 있는 그림', '/blog/payment-order-debtor-objection-service-2026.html': '청록색 배경에 ‘지급명령 이의 2주’가 적혀 있고 저울 문양이 있는 서류 봉투와 주황색 탁상달력이 보이는 그림'}, 'customHtml': False},
    {'file': '연말정산_보험료_건강보험_회사부담분_2026', 'slug': 'payroll-premium-separate-deductions-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2026-12-31', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 계산기 열기', 'ctaHeading': '급여에서 빠진 보험료로 근로소득세를 추산해 보세요', 'ctaDescription': '특별소득공제의 보험료 칸에는 예시의 건강보험료 본인부담분 120만 원만 넣어 보세요. 보장성보험료 80만 원은 더하지 마세요. 이 칸에 더하면 소득공제액이 실제보다 커질 수 있습니다.', 'related': [['/blog/year-end-standard-credit-special-deductions-2026.html', '표준세액공제와 비교할 때 건강보험료 소득공제가 세금에 미치는 영향도 함께 살펴보세요.'], ['/blog/insurance-premium-tax-credit-100m.html', '맞벌이 부부가 서로의 보험료를 내고 있다면 피보험자와 납부자에 따라 누가 공제받을 수 있는지 확인하세요.'], ['/blog/year-end-job-change-prior-employer-2026.html', '올해 직장을 옮겼다면 전 직장 원천징수영수증을 현 직장에 제출하는 이유를 알아보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/year-end-standard-credit-special-deductions-2026.html': '표준세액공제 문구 아래 저울 양쪽에 13만 원과 12만 원을 올려 비교하는 그림', '/blog/insurance-premium-tax-credit-100m.html': '우산이 새겨진 방패와 보험 서류 옆에 보험료 세액공제 100만 원 × 12%를 표시한 그림', '/blog/year-end-job-change-prior-employer-2026.html': '두 회사 건물과 급여 서류 옆에 ‘이직 연말정산 환급받았는데?’라고 적은 그림'}, 'customHtml': False},
    {'file': '증여세_재차증여_납부세액공제_산출세액_2026', 'slug': 'repeat-gift-prior-tax-credit-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2026-12-31', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기 열기', 'ctaHeading': '두 번 받은 1억 원을 증여세 계산기에 입력해 보세요', 'ctaDescription': '‘직계존속 → 성년 수증자’를 고르고 이번 증여가액과 10년 내 동일인 기증여액에 각각 1억 원을 넣으세요. 자진신고 세액공제 3%를 선택합니다. 계산기는 이전 산출세액을 단순 재계산하므로 실제 신고 내역과 법정 공제 한도는 별도로 확인하세요.', 'related': [['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '부모님과 조부모님에게 각각 돈을 받았다면 직계존속 공제 한도가 얼마나 남았는지 확인해 보세요.'], ['/blog/cash-gift-tax-filing-deadline-2026.html', '12월에 현금을 받았다면 이체 내역을 준비하고 신고와 납부를 마칠 날짜를 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/gift-deduction-grandparent-parent-shared-limit-2026.html': '색이 다른 봉투 두 개와 원화 금화 옆에 ‘부모·조부모’, ‘합쳐서 얼마?’라고 적힌 그림', '/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림'}, 'customHtml': False},
    {'file': '상속세_단기재상속_10년_세액공제_한도_2026', 'slug': 'short-term-reinheritance-previous-tax-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2026-12-31', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '상속세 계산기 열기', 'ctaHeading': '이번 상속의 산출세액을 먼저 계산해 보세요', 'ctaDescription': '물려받은 재산과 채무, 상속공제 항목을 입력하고 결과에서 상속세 산출세액을 확인하세요. 계산기는 단기재상속 세액공제를 자동으로 반영하지 않으므로 실제 공제액과 한도는 두 상속의 자료로 따로 계산하세요.', 'related': [['/blog/inheritance-return-end-of-month-deadline-2026.html', '아버지의 사망일을 기준으로 이번 상속세를 언제까지 신고하고 납부해야 하는지 계산해 보세요.'], ['/blog/inheritance-tax-extended-installments-eligibility-2026.html', '공제를 적용한 뒤에도 세금이 남았다면 분납과 연부연납 중 어떤 방법을 쓸 수 있는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/inheritance-return-end-of-month-deadline-2026.html': '짙은 자주색 배경 왼쪽에 흰색 ‘상속세 신고’와 노란색 ‘언제까지?’가 두 줄로 적혀 있고 오른쪽에 빨간 동그라미가 그려진 탁상 달력과 금빛 모래시계, 검은 만년필이 있는 그림', '/blog/inheritance-tax-extended-installments-eligibility-2026.html': '집 모형과 계산기, 동전 옆에 상속세 몇 번에라고 적힌 그림'}, 'customHtml': False},
    {'file': '퇴직연금_DC형_주택구입_담보대출_중도인출_2026', 'slug': 'retirement-pension-collateral-housing-2026', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2026-12-31', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#loan/calculator', 'ctaLabel': '대출금 상환액 비교하기', 'ctaHeading': '잔금을 빌릴 때 매달 얼마씩 갚을까요?', 'ctaDescription': '대출금과 금리, 상환 기간을 입력하고 상환 방식에 따라 월 납입액이 어떻게 달라지는지 비교해 보세요. 일반 대출의 예상 상환액을 계산하며 퇴직연금 담보 한도와 대출 가능 여부는 판정하지 않습니다.', 'related': [['/blog/pension-collateral-rental-deposit-half-2026.html', '집을 사기 전에 전세보증금부터 마련해야 한다면 담보 한도와 사업장별 1회 제한을 확인해 보세요.'], ['/blog/dc-employer-contribution-wages-2026.html', '내 DC형 계좌에 회사가 매년 얼마를 넣어야 하는지 연간 임금총액을 기준으로 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/pension-collateral-rental-deposit-half-2026.html': '‘퇴직연금 담보 한도?’ 문구와 자물쇠, 동전이 그려진 그림', '/blog/dc-employer-contribution-wages-2026.html': '남색 배경에 계산기와 동전, ‘퇴직연금 DC형 회사 부담금’ 문구가 있는 그림'}, 'customHtml': False},
    {'file': '증여세_신고_부모_대납_추가증여_2026', 'slug': 'gift-tax-paid-by-parent-2026', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2026-12-31', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 예상액 계산하기', 'ctaHeading': '부모님이 대신 낸 세금을 합치면 얼마나 더 낼까요?', 'ctaDescription': '성년 자녀 기준으로 이번 증여액에 485만 원, 10년 내 기증여액에 1억 원을 입력하고 신고세액공제 3%를 적용해 보세요. 계산기는 대납이 증여에 해당하는지나 부모의 연대납부의무를 판단하지 않습니다.', 'related': [['/blog/repeat-gift-prior-tax-credit-2026.html', '부모님께 돈을 두 번 받았다면 첫 증여의 산출세액을 얼마까지 공제할 수 있는지 확인해 보세요.'], ['/blog/gift-tax-nonresident-joint-liability-2026.html', '해외에 사는 자녀에게 국내 아파트를 줄 때 부모도 증여세를 낼 의무가 생기는 경우를 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/repeat-gift-prior-tax-credit-2026.html': '‘증여세 합산 먼저 낸 세금’ 문구 옆에 놓인 선물 상자와 확인 표시가 있는 영수증, 금화', '/blog/gift-tax-nonresident-joint-liability-2026.html': '‘증여세 부모도 낼까?’ 문구와 아파트, 집 열쇠를 그린 그림'}, 'customHtml': False},
    {'file': '연차계산기_장기근속_가산휴가_2027', 'slug': 'annual-leave-long-service-extra-days-2027', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2027-01-01', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '재직기간과 예상 퇴직금 확인하기', 'ctaHeading': '퇴사를 앞두고 근속기간도 확인하고 싶다면', 'ctaDescription': '퇴직금 계산기에 입사일과 퇴직일을 입력해 재직기간을 확인할 수 있습니다. 연차 발생일과 휴가 일수는 위 표에서 입사일을 기준으로 따로 계산하세요.', 'related': [['/blog/annual-leave-monthly-accrual-under-one-year-2026.html', '입사 초기 월별로 생긴 휴가가 첫 1년을 채운 뒤 받는 15일과 어떻게 다른지 비교해 보세요.'], ['/blog/maternity-leave-annual-attendance-2026.html', '출산전후휴가를 다녀왔다면 실제 출근한 날이 적어도 출근율 요건을 충족하는지 확인해 보세요.'], ['/blog/unused-leave-pay-final-month-2026.html', '쓰지 못한 연차가 남았다면 급여 인상 전후 어느 달의 통상임금으로 수당을 계산하는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/annual-leave-monthly-accrual-under-one-year-2026.html': '탁상 달력과 사원증 옆에 1년 미만 연차 최대 11일이라고 적힌 이미지', '/blog/maternity-leave-annual-attendance-2026.html': '‘출산휴가 연차’, ‘75% → 100%’ 문구와 초록 체크 표시가 있는 달력, 아기 신발이 보이는 그림', '/blog/unused-leave-pay-final-month-2026.html': '남색 배경에 ‘연차수당’과 ‘3일 남으면?’이 두 줄로 적혀 있고 탁상달력과 원화 동전이 놓인 그림'}, 'customHtml': False},
    {'file': '실업급여_수급기간_만50세_이직일_소정급여일수_2027', 'slug': 'unemployment-benefit-age-fifty-at-separation-2027', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2027-01-02', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '예상 퇴직금 계산하기', 'ctaHeading': '퇴직 후 생활비를 계획할 때 퇴직금도 따로 계산해 보세요', 'ctaDescription': '입사일과 퇴직일, 퇴직 전 3개월 임금으로 예상 퇴직금을 계산할 수 있습니다. 구직급여 지급일수와 금액은 거주지 관할 고용센터에서 확인하세요.', 'related': [['/blog/unemployment-benefit-180-paid-days-2026.html', '신청 자격을 판단하는 180일에 유급휴일과 무급 결근이 어떻게 반영되는지 비교합니다.'], ['/blog/unemployment-benefits-late-claim-window-2026.html', '퇴사 후 6개월이 지나 신청하면 180일분을 모두 받을 시간이 남는지 달력으로 계산합니다.'], ['/blog/unemployment-benefit-seven-day-waiting-2026.html', '실업 신고일부터 대기기간 7일을 세고 처음 지급받을 수 있는 날짜를 확인합니다.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/unemployment-benefit-180-paid-days-2026.html': '짙은 파란색 바탕에 큰 체크 표시가 있는 초록색 탁상달력과 노란 연필, ‘실업급여 180일 계산’ 문구가 있는 그림', '/blog/unemployment-benefits-late-claim-window-2026.html': '진한 남색 바탕에 달력과 모래시계가 놓인 그림과 ‘실업급여 180일 다 받을까?’ 문구', '/blog/unemployment-benefit-seven-day-waiting-2026.html': '보라색 배경에 ‘실업급여 대기기간 7일’ 문구와 탁상달력, 모래시계가 보이는 그림'}, 'customHtml': False},
    {'file': '연말정산_이직_공백기_신용카드_공제_2027', 'slug': 'year-end-credit-card-job-gap-2027', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2027-01-02', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/employment', 'ctaLabel': '근로소득세 연말정산 계산기', 'ctaHeading': '두 회사의 급여를 합쳐 연말정산 결과를 예상해 보세요', 'ctaDescription': '귀속연도를 2026년으로 선택하고 두 직장의 총급여와 기납부세액을 합쳐 입력하세요. 신용카드 사용액을 따로 입력하는 항목이 없어 카드 공제는 별도로 확인해야 합니다.', 'related': [['/blog/year-end-job-change-prior-employer-2026.html', '전 직장에서 퇴사할 때 이미 환급을 받았다면 새 회사에 어떤 자료를 내야 하는지 확인하세요.'], ['/blog/credit-card-deduction-25-percent.html', '근무 기간에 신용카드와 체크카드를 함께 썼다면 총급여의 25%를 넘는 금액에 어떤 공제율이 적용되는지 비교해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/year-end-job-change-prior-employer-2026.html': '두 회사 건물과 급여 서류 옆에 ‘이직 연말정산 환급받았는데?’라고 적은 그림', '/blog/credit-card-deduction-25-percent.html': '카드 소득공제와 총급여 25% 문구 옆에 빨간 신용카드와 초록색 체크카드, 금화가 놓인 그림'}, 'customHtml': False},
    {'file': '주휴수당_지급조건_4주평균_소정근로시간_15시간_2027', 'slug': 'weekly-pay-four-week-scheduled-hours-2027', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2027-01-02', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/hourly-wage', 'ctaLabel': '시급 계산기', 'ctaHeading': '약정한 시급으로 예상 주급을 확인해 보세요', 'ctaDescription': '약정한 시급을 직접 입력하세요. 최저시급 적용 버튼을 누르면 2026년 기준 10,320원이 입력됩니다. 1일 근로시간과 주 근무일수로 계산하며, 매주 달라지는 근무시간의 4주 평균이나 개근 여부는 자동으로 판정하지 않습니다.', 'related': [['/blog/variable-pay-wage-statement-calculation-2026.html', '대타로 더 일한 한 시간의 임금이 어디에 들어갔는지 궁금하다면 임금명세서의 항목별 계산 방법을 확인하세요.'], ['/blog/weekly-holiday-pay-final-week-resignation-2026.html', '퇴사를 앞두고 있다면 마지막 출근일과 근로관계가 끝나는 날에 따라 마지막 주 주휴수당이 어떻게 달라지는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/variable-pay-wage-statement-calculation-2026.html': '왼쪽에 ‘임금명세서’와 ‘입금액만?’이 두 줄로 적혀 있고 오른쪽에 급여 내역이 적힌 종이와 돋보기, 작은 시계가 있는 입체 그림', '/blog/weekly-holiday-pay-final-week-resignation-2026.html': '보라색 바탕에 ‘주휴수당’과 ‘퇴사 주에도?’가 두 줄로 적혀 있고 주황색 짐 상자와 화분, 시계, 달력이 놓인 그림'}, 'customHtml': False},
    {'file': '동거주택_상속공제_미성년_동거기간_계산_2027', 'slug': 'inheritance-home-cohabitation-minor-years-2027', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2027-01-02', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '상속세 계산기', 'ctaHeading': '동거기간과 주택 요건을 확인한 뒤 예상 세액을 계산해 보세요', 'ctaDescription': '요건을 충족한다면 ‘동거주택 상속공제’를 선택하고 ‘동거주택 가액’에 해당 주택의 담보채무를 뺀 금액을 입력하세요. 계산기는 미성년 기간이나 세대별 주택 보유 이력을 자동으로 판정하지 않습니다.', 'related': [['/blog/inheritance-return-end-of-month-deadline-2026.html', '함께 산 기간을 확인했다면 사망일이 속한 달을 기준으로 상속세 신고기한을 계산해 보세요.'], ['/blog/inheritance-net-financial-assets-debt-2027.html', '예금과 은행 대출도 물려받았다면 금융재산 상속공제에 쓰는 순금융재산을 계산해 보세요.'], ['/blog/inherited-home-acquisition-tax-2026.html', '주택을 상속받은 자녀가 취득세를 계산할 때 어떤 금액을 기준으로 삼는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/inheritance-return-end-of-month-deadline-2026.html': '짙은 자주색 배경 왼쪽에 흰색 ‘상속세 신고’와 노란색 ‘언제까지?’가 두 줄로 적혀 있고 오른쪽에 빨간 동그라미가 그려진 탁상 달력과 금빛 모래시계, 검은 만년필이 있는 그림', '/blog/inheritance-net-financial-assets-debt-2027.html': '‘상속세 공제 2천만 원?’ 문구와 통장, 동전, 은행 서류를 담은 AI 삽화', '/blog/inherited-home-acquisition-tax-2026.html': '아파트와 계산기 옆에 상속 취득세 2.8%와 0.8%라고 적은 이미지'}, 'customHtml': False},
    {'file': '미성년자_증여세_성년_추가공제_계산_2027', 'slug': 'gift-deduction-minor-to-adult-2027', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2027-01-02', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기', 'ctaHeading': '성년 자녀가 4천만 원을 받을 때 예상 납부액을 확인해 보세요', 'ctaDescription': '2027년과 ‘직계존속 → 성년 수증자’를 선택하세요. 이번 증여가액 4천만 원과 기증여액 2천만 원을 입력하고 신고세액공제 3%를 적용하세요.', 'related': [['/blog/gift-deduction-grandparent-parent-shared-limit-2026.html', '조부모에게도 돈을 받았다면 부모와 조부모의 증여가 자녀의 공제 한도에 어떻게 반영되는지 확인하세요.'], ['/blog/repeat-gift-prior-tax-credit-2026.html', '첫 증여 때 세금을 냈다면 두 번째 증여의 산출세액에서 얼마를 뺄 수 있는지 계산해 보세요.'], ['/blog/cash-gift-tax-filing-deadline-2026.html', '현금을 받은 달을 기준으로 증여세 신고와 납부를 언제까지 마쳐야 하는지 확인하세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/gift-deduction-grandparent-parent-shared-limit-2026.html': '‘증여세 공제 따로 5천?’ 문구와 아버지와 할머니의 증여를 나타내는 두 봉투', '/blog/repeat-gift-prior-tax-credit-2026.html': '‘증여세 합산 먼저 낸 세금’ 문구 옆에 놓인 선물 상자와 확인 표시가 있는 영수증, 금화', '/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림'}, 'customHtml': False},
    {'file': '배우자_증여세_현금_두번_남은공제_2027', 'slug': 'spouse-cash-gift-second-transfer-2027', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2027-01-01', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/gift', 'ctaLabel': '증여세 계산기로 예상 납부액 비교하기', 'ctaHeading': '같은 배우자에게 더 받는 금액을 바꿔 보세요', 'ctaDescription': '2027년을 선택하고 이전 증여액은 4억 원으로 둡니다. 자진신고 세액공제 3%를 선택한 상태에서 이번 증여가액을 2억 원과 3억 원으로 바꿔 결과를 비교해 보세요.', 'related': [['/blog/repeat-gift-prior-tax-credit-2026.html', '지난번에 낸 증여세가 있다면 부모님에게 두 번 받은 사례로 이전 세액을 공제하는 순서를 확인하세요.'], ['/blog/cash-gift-tax-filing-deadline-2026.html', '연말에 받은 현금은 이듬해 몇 월까지 신고하는지 확인하고 이체 내역과 접수증을 챙겨 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/repeat-gift-prior-tax-credit-2026.html': '‘증여세 합산 먼저 낸 세금’ 문구 옆에 놓인 선물 상자와 확인 표시가 있는 영수증, 금화', '/blog/cash-gift-tax-filing-deadline-2026.html': '짙은 자주색 바탕에 ‘12월 증여’와 ‘신고 기한’이 두 줄로 적혀 있고 현금 봉투 옆에 3월 31일 달력이 놓인 그림'}, 'customHtml': False},
    {'file': '상속세_금융재산_상속공제_예금_은행대출_2027', 'slug': 'inheritance-net-financial-assets-debt-2027', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2027-01-01', 'readMin': 5, 'showThumbnail': True, 'inlineTool': 'net-financial-deduction', 'ctaHref': 'https://taxcalc.co.kr/blog/inheritance-net-financial-assets-debt-2027.html#financial-deduction', 'ctaLabel': '금융재산 상속공제 계산기로 돌아가기', 'ctaHeading': '은행 대출이 얼마일 때 공제액이 달라질까요?', 'ctaDescription': '금융재산은 1억 원으로 두고 금융채무에 0원과 8,500만 원을 차례로 넣어 보세요. 공제액이 2천만 원에서 1,500만 원으로 바뀌는 이유를 순금융재산에서 확인할 수 있습니다.', 'related': [['/blog/inheritance-asset-lookup-deadline-2026.html', '부모님이 거래하던 은행을 모두 모른다면 예금과 대출을 한꺼번에 조회하는 절차부터 확인하세요.'], ['/blog/inheritance-return-end-of-month-deadline-2026.html', '은행 증명서를 준비할 때 사망일을 기준으로 상속세 신고와 납부를 언제까지 마쳐야 하는지 계산해 보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/inheritance-asset-lookup-deadline-2026.html': '안심상속 신청 기한 1년 문구와 달력, 봉투, 집 열쇠', '/blog/inheritance-return-end-of-month-deadline-2026.html': '짙은 자주색 배경 왼쪽에 흰색 ‘상속세 신고’와 노란색 ‘언제까지?’가 두 줄로 적혀 있고 오른쪽에 빨간 동그라미가 그려진 탁상 달력과 금빛 모래시계, 검은 만년필이 있는 그림'}, 'customHtml': False},
    {'file': '상속세_일괄공제_배우자_단독상속_협의분할_2027', 'slug': 'inheritance-sole-spouse-lump-sum-2027', 'category': 'inherit', 'categoryLabel': '상속·증여', 'normalizeRelatedAmounts': True, 'date': '2027-01-01', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#inherit/inheritance', 'ctaLabel': '상속세 계산기로 예상 세액 살펴보기', 'ctaHeading': '상속재산 규모에 따른 예상 세액이 궁금하다면', 'ctaDescription': '계산기는 기초공제와 인적공제의 합계를 5억 원과 자동 비교합니다. 법정 단독상속과 협의분할을 구분하지 못하므로 배우자가 처음부터 유일한 상속인이었다면 공제액이 과다하게 표시될 수 있습니다.', 'related': [['/blog/inheritance-spouse-zero-share-deduction-2026.html', '배우자가 받은 재산이 없을 때도 배우자 상속공제를 받을 수 있는지 두 가구의 공제 한도를 비교합니다.'], ['/blog/inheritance-order-predeceased-child-2026.html', '자녀가 먼저 세상을 떠났다면 며느리와 손주가 어느 몫을 이어받는지 확인해 보세요.'], ['/blog/inheritance-return-end-of-month-deadline-2026.html', '사망한 달의 말일부터 신고기한을 계산하고 마지막 날이 토요일이면 언제까지 신고할 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/inheritance-spouse-zero-share-deduction-2026.html': '남색 배경에 집 모형과 금색 열쇠가 있고 ‘배우자 몫 0원’, ‘5억 공제?’라고 적힌 그림', '/blog/inheritance-order-predeceased-child-2026.html': '‘상속순위’와 ‘며느리도?’ 문구 옆에 놓인 가족사진 액자와 집 모형', '/blog/inheritance-return-end-of-month-deadline-2026.html': '짙은 자주색 배경 왼쪽에 흰색 ‘상속세 신고’와 노란색 ‘언제까지?’가 두 줄로 적혀 있고 오른쪽에 빨간 동그라미가 그려진 탁상 달력과 금빛 모래시계, 검은 만년필이 있는 그림'}, 'customHtml': False},
    {'file': '실업급여_수급기간_연기_출산_소정급여일수_2027', 'slug': 'unemployment-benefit-birth-extension-2027', 'category': 'labor', 'categoryLabel': '근로 세금', 'normalizeRelatedAmounts': True, 'date': '2027-01-01', 'readMin': 5, 'showThumbnail': True, 'ctaHref': 'https://taxcalc.co.kr/#income/severance', 'ctaLabel': '예상 퇴직금 계산하기', 'ctaHeading': '구직급여를 받지 않는 동안 생활비는 얼마나 마련할 수 있을까요?', 'ctaDescription': '입사일과 퇴직일, 퇴직 전 3개월 임금을 입력해 예상 퇴직금을 확인해 보세요. 퇴직 후 생활비 계획에 참고할 수 있으며 실업급여 수급기간이나 지급일수는 계산하지 않습니다.', 'related': [['/blog/unemployment-benefits-late-claim-window-2026.html', '퇴사 후 6개월이 지나 처음 신청한다면 만료일까지 180일분을 받을 시간이 남는지 계산해 보세요.'], ['/blog/unemployment-sickness-benefit-claim-2026.html', '출산으로 실업인정을 받지 못했다면 상병급여를 청구할 수 있는 기한과 지급일수를 확인하세요.'], ['/blog/unemployment-benefit-resignation-childcare-2026.html', '아이를 돌보려고 스스로 퇴사했다면 어떤 경우에 구직급여 수급자격을 인정받을 수 있는지 살펴보세요.']], 'relatedHeading': '함께 읽으면 좋은 글', 'relatedImageAlt': {'/blog/unemployment-benefits-late-claim-window-2026.html': '진한 남색 바탕에 달력과 모래시계가 놓인 그림과 ‘실업급여 180일 다 받을까?’ 문구', '/blog/unemployment-sickness-benefit-claim-2026.html': '탁상 달력과 의료 서류, 계산기 옆에 상병급여 지급일수 계산이라고 적힌 이미지', '/blog/unemployment-benefit-resignation-childcare-2026.html': '아이 가방과 달력, 서류철 옆에 육아 퇴사 실업급여 조건이라고 적힌 이미지'}, 'customHtml': False},
]

# ---------------------------------------------------------------------------
# 마크다운 → HTML 변환 (단순 패턴 기반)
# ---------------------------------------------------------------------------

INLINE_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
INLINE_LINK_RE = re.compile(r"\[(.+?)\]\((.+?)\)")
INLINE_CODE_RE = re.compile(r"`([^`]+?)`")


def inline_format(s: str) -> str:
    """인라인 마크다운 (볼드/링크/코드) 변환. 텍스트는 이미 escape 된 상태로 들어옴."""
    # 코드부터(다른 변환이 코드 안 내용을 건드리지 않도록)
    s = INLINE_CODE_RE.sub(r"<code>\1</code>", s)
    s = INLINE_BOLD_RE.sub(r"<strong>\1</strong>", s)
    s = INLINE_LINK_RE.sub(r'<a href="\2">\1</a>', s)
    return s


def md_to_html(md: str) -> str:
    """문단 단위로 마크다운을 HTML 로 변환."""
    lines = md.split("\n")
    out = []
    i = 0
    in_list = None
    para_buf = []

    def flush_para():
        nonlocal para_buf
        if para_buf:
            text = " ".join(line.strip() for line in para_buf if line.strip())
            if text:
                out.append(f"<p>{inline_format(html_escape(text))}</p>")
            para_buf = []

    def close_list():
        nonlocal in_list
        if in_list:
            out.append(f"</{in_list}>")
            in_list = None

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # 본문 삽화는 독립된 줄에 ![한국어 설명](/images/blog/slug-01.webp)로 작성한다.
        if stripped.startswith("!["):
            image = re.fullmatch(r"!\[([^\]]+)\]\((/images/blog/[a-z0-9][a-z0-9_-]*\.webp)\)", stripped)
            if not image or not re.search(r"[가-힣]", image[1]):
                raise ValueError(f"본문 이미지 경로 또는 한국어 대체 텍스트 확인: {stripped}")
            alt, src = image.groups()
            if not (ROOT / src.lstrip("/")).is_file():
                raise FileNotFoundError(f"본문 이미지 파일 없음: {src}")
            flush_para()
            close_list()
            out.append(f'<figure style="margin:24px 0"><img src="{src}" '
                       f'alt="{html_escape(alt.strip())}" loading="lazy" decoding="async" '
                       'style="display:block;max-width:100%;height:auto;margin:auto"></figure>')
            i += 1
            continue

        if stripped.startswith('|') and i + 1 < len(lines) and re.fullmatch(r'\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*', lines[i + 1]):
            flush_para()
            close_list()
            cells = lambda row: [inline_format(html_escape(cell.strip())) for cell in row.strip().strip('|').split('|')]
            headers = cells(stripped)
            out.append('<div class="table-scroll"><table><thead><tr>' + ''.join(f'<th>{cell}</th>' for cell in headers) + '</tr></thead><tbody>')
            i += 2
            while i < len(lines) and lines[i].strip().startswith('|'):
                row = cells(lines[i])
                out.append('<tr>' + ''.join(f'<td>{cell}</td>' for cell in row) + '</tr>')
                i += 1
            out.append('</tbody></table></div>')
            continue

        # 수평선
        if stripped == "---":
            flush_para()
            close_list()
            i += 1
            continue

        # 빈 줄
        if not stripped:
            flush_para()
            close_list()
            i += 1
            continue

        # H1, H2, H3
        h_match = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if h_match:
            flush_para()
            close_list()
            level = len(h_match.group(1))
            text = inline_format(html_escape(h_match.group(2).strip().rstrip("#").strip()))
            out.append(f"<h{level}>{text}</h{level}>")
            i += 1
            continue

        # 인용 (BlockQuote)
        if stripped.startswith("> "):
            flush_para()
            close_list()
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith("> "):
                quote_lines.append(lines[i].strip()[2:])
                i += 1
            qtext = " ".join(quote_lines).strip()
            out.append(f'<blockquote class="quote">{inline_format(html_escape(qtext))}</blockquote>')
            continue

        # 리스트 (- )
        if stripped.startswith("- "):
            flush_para()
            if in_list and in_list != "ul":
                close_list()
            if not in_list:
                out.append("<ul>")
                in_list = "ul"
            item_text = inline_format(html_escape(stripped[2:].strip()))
            out.append(f"<li>{item_text}</li>")
            i += 1
            continue

        # 번호 리스트 (1. )
        ordered_match = re.match(r"^\d+\.\s+(.*)$", stripped)
        if ordered_match:
            flush_para()
            if in_list and in_list != "ol":
                close_list()
            if not in_list:
                out.append("<ol>")
                in_list = "ol"
            item_text = inline_format(html_escape(ordered_match.group(1).strip()))
            out.append(f"<li>{item_text}</li>")
            i += 1
            continue

        # 일반 문단
        para_buf.append(line)
        i += 1

    flush_para()
    close_list()
    return "\n".join(out)


# ---------------------------------------------------------------------------
# 원고 파싱
# ---------------------------------------------------------------------------

THUMB_RE = re.compile(r"^`(thumbnail_[a-z0-9_]+\.png)`\s*$", re.MULTILINE)
THUMB_ALT_RE = re.compile(r"^\*\*썸네일 alt\*\*\s*:\s*(.+?)$", re.MULTILINE)
HASHTAG_RE = re.compile(r"^\*\*해시태그\*\*\s*:\s*(.+?)$", re.MULTILINE)
META_DESC_RE = re.compile(r"^\*\*메타 디스크립션\*\*\s*:\s*(.+?)$", re.MULTILINE)
BLOCKQUOTE_DESC_RE = re.compile(r"^>\s+(.+?)$", re.MULTILINE)


def parse_post(md_path: Path) -> dict:
    """원고에서 제목·요약·해시태그 등을 추출 + 본문 마크다운 반환."""
    raw = md_path.read_text(encoding="utf-8")

    # 제목: 첫 # 줄
    title_match = re.search(r"^#\s+(.+?)$", raw, re.MULTILINE)
    if not title_match:
        raise ValueError(f"{md_path.name}: H1 제목 없음")
    title = title_match.group(1).strip()

    # 메타 디스크립션
    desc = ""
    m = META_DESC_RE.search(raw)
    if m:
        desc = m.group(1).strip()
    else:
        # blockquote 형식도 허용
        m = BLOCKQUOTE_DESC_RE.search(raw)
        if m:
            desc = m.group(1).strip()

    # 썸네일
    thumb = ""
    m = THUMB_RE.search(raw)
    if m:
        thumb = m.group(1).strip()

    thumb_alt = ""
    m = THUMB_ALT_RE.search(raw)
    if m:
        thumb_alt = m.group(1).strip()

    # 해시태그
    hashtags = []
    m = HASHTAG_RE.search(raw)
    if m:
        hashtags = [
            t.strip().lstrip("#")
            for t in re.split(r"\s+", m.group(1).strip())
            if t.strip().lstrip("#")
        ]

    # 본문 추출: 제목 이후 + 메타·썸네일·해시태그 라인 제거
    body = raw.split(title_match.group(0), 1)[1]
    # 메타 라인 제거
    body = META_DESC_RE.sub("", body)
    body = re.sub(r"^\*\*썸네일 파일명\*\*[ \t]*:[^\n]*$", "", body, flags=re.MULTILINE)
    body = re.sub(r"^`thumbnail_[a-z0-9_]+\.png`\s*$", "", body, flags=re.MULTILINE)
    body = re.sub(r"^\*\*썸네일 alt\*\*\s*:.+?$", "", body, flags=re.MULTILINE)
    body = re.sub(r"^\*\*해시태그\*\*\s*:.+?$", "", body, flags=re.MULTILINE)
    # 첫 blockquote(메타 디스크립션 자리)는 한 번만 제거
    body = re.sub(r"^>\s+.+?\n", "", body, count=1, flags=re.MULTILINE)

    # 첫 H1 이후 본문에서 첫 --- 구분선까지가 메타 영역이면 제거하는 경우가 있어 안전하게 제거 한 번
    # (현재 구조에서 첫 --- 다음이 실제 본문)
    body = body.strip()

    return {
        "title": title,
        "description": desc,
        "thumbnail": thumb,
        "thumbnail_alt": thumb_alt,
        "hashtags": hashtags,
        "body_md": body,
    }


def make_excerpt(desc: str, max_len: int = 160) -> str:
    """카드용 요약. description 활용."""
    if len(desc) <= max_len:
        return desc
    return desc[: max_len - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# 페이지 렌더링
# ---------------------------------------------------------------------------

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
  <script defer src="/js/analytics.js?v=1"></script>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{description}">
  <meta name="keywords" content="{keywords}">
  <meta name="author" content="세금계산기">
  <meta name="theme-color" content="#2563EB">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <meta name="googlebot" content="index, follow">
  <meta name="google-adsense-account" content="ca-pub-2792604427181547">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2792604427181547" crossorigin="anonymous"></script>
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <link rel="apple-touch-icon" href="/og-image.png">
  <link rel="canonical" href="https://taxcalc.co.kr/blog/{slug}.html">

  <meta property="og:type" content="article">
  <meta property="og:site_name" content="세금계산기">
  <meta property="og:title" content="{og_title}">
  <meta property="og:description" content="{description}">
  <meta property="og:url" content="https://taxcalc.co.kr/blog/{slug}.html">
  <meta property="og:image" content="https://taxcalc.co.kr/thumbnails/{slug}.webp">
  <meta property="og:image:alt" content="{image_alt}">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:locale" content="ko_KR">
  <meta property="article:published_time" content="{date}">
  <meta property="article:modified_time" content="{modified}">
  <meta property="article:section" content="{category_label}">

  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{og_title}">
  <meta name="twitter:description" content="{description}">
  <meta name="twitter:image" content="https://taxcalc.co.kr/thumbnails/{slug}.webp">
  <meta name="twitter:image:alt" content="{image_alt}">

  <title>{title} | 세금계산기 블로그</title>

  <link rel="preconnect" href="https://cdn.jsdelivr.net">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
  <style>.table-scroll{{overflow-x:auto;margin:24px 0}}.table-scroll table{{width:100%;border-collapse:collapse;min-width:320px}}.table-scroll th,.table-scroll td{{padding:10px 12px;border:1px solid #ddd;text-align:left}}.table-scroll th{{background:#f3f4f6}}</style>

  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    "headline": {headline_json},
    "description": {description_json},
    "image": "https://taxcalc.co.kr/thumbnails/{slug}.webp",
    "author": {{ "@type": "Organization", "name": "세금계산기", "url": "https://taxcalc.co.kr/" }},
    "publisher": {{
      "@type": "Organization",
      "name": "세금계산기",
      "logo": {{ "@type": "ImageObject", "url": "https://taxcalc.co.kr/og-image.png" }}
    }},
    "datePublished": "{date}",
    "dateModified": "{modified}",
    "mainEntityOfPage": "https://taxcalc.co.kr/blog/{slug}.html",
    "articleSection": {category_label_json},
    "inLanguage": "ko"
  }}
  </script>

  <script type="application/ld+json">
  {{
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    "itemListElement": [
      {{ "@type": "ListItem", "position": 1, "name": "세금계산기", "item": "https://taxcalc.co.kr/" }},
      {{ "@type": "ListItem", "position": 2, "name": "블로그", "item": "https://taxcalc.co.kr/blog/" }},
      {{ "@type": "ListItem", "position": 3, "name": {title_json}, "item": "https://taxcalc.co.kr/blog/{slug}.html" }}
    ]
  }}
  </script>

  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: 'Pretendard', -apple-system, sans-serif; background: #f8f9fa; color: #1f2937; line-height: 1.85; }}
    .top-bar {{ background: #2563EB; padding: 14px 24px; display: flex; align-items: center; gap: 12px; }}
    .top-bar a {{ color: white; text-decoration: none; font-size: 18px; font-weight: 700; display: flex; align-items: center; gap: 10px; }}
    .top-bar .logo-mark {{ width: 34px; height: 34px; background: white; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 900; color: #2563EB; }}
    .breadcrumb {{ background: #eef2ff; padding: 10px 24px; font-size: 13px; color: #4338ca; }}
    .breadcrumb a {{ color: #4338ca; text-decoration: none; }}
    .breadcrumb a:hover {{ text-decoration: underline; }}
    .container {{ max-width: 760px; margin: 0 auto; padding: 36px 20px 80px; }}
    .meta-line {{ display: flex; gap: 14px; align-items: center; flex-wrap: wrap; font-size: 13px; color: #6b7280; margin-bottom: 14px; }}
    .meta-line .tag {{ background: #eef2ff; color: #4338ca; padding: 3px 10px; border-radius: 6px; font-weight: 600; }}
    article h1 {{ font-size: 28px; font-weight: 800; color: #111827; margin: 0 0 14px; letter-spacing: -0.5px; line-height: 1.4; }}
    .lead {{ font-size: 17px; color: #4b5563; margin: 0 0 28px; padding: 18px 22px; background: white; border-left: 4px solid #2563EB; border-radius: 0 10px 10px 0; }}
    article h2 {{ font-size: 22px; font-weight: 700; color: #1e40af; margin: 44px 0 14px; padding-bottom: 10px; border-bottom: 2px solid #dbeafe; line-height: 1.4; }}
    article h3 {{ font-size: 17px; font-weight: 700; color: #1f2937; margin: 24px 0 10px; }}
    article p {{ margin-bottom: 16px; font-size: 16px; }}
    article ul {{ margin: 10px 0 20px 22px; font-size: 15.5px; }}
    article ul li {{ margin-bottom: 8px; line-height: 1.7; }}
    article strong {{ color: #111827; font-weight: 700; }}
    article a {{ color: #2563EB; }}
    article code {{ background: #f3f4f6; padding: 1px 6px; border-radius: 4px; font-size: 14px; }}
    .quote {{ background: #fffbeb; border-left: 4px solid #f59e0b; padding: 16px 22px; margin: 22px 0; border-radius: 0 10px 10px 0; font-size: 15px; color: #78350f; line-height: 1.7; }}
    .quote strong {{ color: #92400e; }}
    .source-note {{ background: #f8fafc; border: 1px solid #dbeafe; border-radius: 10px; padding: 16px 20px; margin: 32px 0 20px; font-size: 14px; color: #475569; }}
    .source-note strong {{ display: block; color: #1e40af; margin-bottom: 6px; }}
    .cta-box {{ background: linear-gradient(135deg, #2563EB 0%, #1E40AF 100%); color: white; padding: 32px 28px; border-radius: 14px; text-align: center; margin: 40px 0 24px; box-shadow: 0 8px 24px rgba(37,99,235,0.25); }}
    .cta-box h3 {{ color: white; font-size: 22px; font-weight: 700; margin: 0 0 10px; border: none; padding: 0; }}
    .cta-box p {{ font-size: 15px; opacity: 0.95; margin-bottom: 20px; }}
    .cta-btn {{ display: inline-block; background: white; color: #2563EB; padding: 14px 32px; border-radius: 10px; text-decoration: none; font-weight: 700; font-size: 16px; transition: transform 0.15s; }}
    .cta-btn:hover {{ transform: translateY(-2px); }}
    .related-articles {{ margin-top: 48px; background: white; border: 1px solid #e5e7eb; border-radius: 12px; padding: 24px; }}
    .related-articles h2 {{ margin: 0 0 14px; font-size: 17px; border: none; padding: 0; color: #1f2937; }}
    .related-articles a {{ display: block; padding: 12px 14px; background: #f3f4f6; border-radius: 8px; text-decoration: none; color: #1f2937; font-size: 14px; font-weight: 500; margin-top: 8px; }}
    .related-articles a:hover {{ background: #dbeafe; color: #1e40af; }}
    .related-articles .related-card {{ display: flex; gap: 14px; align-items: center; background: #f8fafc; border: 1px solid #dbe4f0; padding: 12px; }}
    .related-articles .related-card:hover {{ background: #eff6ff; border-color: #93c5fd; }}
    .related-card img {{ flex: none; width: clamp(72px, 20vw, 122px); height: auto; aspect-ratio: 1200 / 630; object-fit: cover; border-radius: 6px; }}
    .related-card span {{ min-width: 0; overflow-wrap: anywhere; }}
    .related-card strong {{ display: block; line-height: 1.45; }}
    .related-card small {{ display: block; margin-top: 4px; font-size: 13px; line-height: 1.5; color: #475569; }}
    footer {{ background: #111827; color: #9ca3af; padding: 32px 24px; text-align: center; font-size: 13px; margin-top: 60px; }}
    footer a {{ color: #d1d5db; text-decoration: none; margin: 0 8px; }}
    footer a:hover {{ color: white; }}
    @media (max-width: 640px) {{
      article h1 {{ font-size: 22px; }}
      article h2 {{ font-size: 19px; }}
      article > p:not(.lead) {{ margin-bottom: 20px; }}
      article > p, article h1, article h2, article h3 {{ word-break: keep-all; overflow-wrap: anywhere; }}
      article .table-scroll table:has(th:nth-child(2):last-child) {{ min-width: 0; }}
      article .table-scroll table:has(th:nth-child(3):last-child) {{ min-width: 0; table-layout: fixed; }}
      article .table-scroll th:first-child:nth-last-child(3) {{ width: 24%; }}
      article .table-scroll th, article .table-scroll td {{ font-size: 14px; line-height: 1.75; padding: 12px 7px; word-break: keep-all; overflow-wrap: anywhere; }}
      .container {{ padding: 24px 16px 60px; }}
    }}
  </style>
</head>
<body>
  <div class="top-bar">
    <a href="/">
      <div class="logo-mark">₩</div>
      세금계산기
    </a>
  </div>

  <nav class="breadcrumb" aria-label="breadcrumb">
    <a href="/">홈</a> &rsaquo;
    <a href="/blog/">블로그</a> &rsaquo;
    <span>{breadcrumb_title}</span>
  </nav>

  <article class="container">
    <div class="meta-line">
      <span class="tag">{category_label}</span>
      <span>{date_display}</span>
      <span>&middot; 읽는 시간 약 {read_min}분</span>
    </div>

    <h1>{title}</h1>

    <p class="lead">{description}</p>

    {hero_image}
    {body_html}

    <div class="source-note">
      <strong>자료 기준 및 검토 안내</strong>
      <p style="margin:0">세금계산기 운영팀이 국세청, 행정안전부, 위택스, 법제처 국가법령정보센터 등 공개 자료를 기준으로 작성했습니다. 한시 감면·지역별 조례·개별 예외는 바뀔 수 있으므로 실제 신고 전 공식 기관에서 최종 확인하세요.</p>
    </div>

    <div class="cta-box">
      <h3>{cta_heading}</h3>
      <p>{cta_description}</p>
      <a href="{cta_href}" class="cta-btn">{cta_label} →</a>
    </div>

    <div class="related-articles">
      <h2>{related_heading}</h2>
      {related_html}
    </div>
  </article>

  <footer>
    <div>© 2026 세금계산기 (taxcalc.co.kr) · 모든 계산은 참고용입니다</div>
    <div style="margin-top:10px">
      <a href="/">홈</a> &middot;
      <a href="/blog/">블로그</a> &middot;
      <a href="/about.html">사이트 소개</a> &middot;
      <a href="/privacy.html">개인정보처리방침</a> &middot;
      <a href="/contact.html">문의하기</a>
    </div>
  </footer>
</body>
</html>
"""


def render_related_link(href: str, reason: str, fallback_alt: str = '', normalize_amounts: bool = False) -> str:
    link = html_escape(href)
    label = html_escape(reason)
    match = re.fullmatch(r'/blog/([a-z0-9-]+)\.html', href)
    if not match:
        return f'<a href="{link}">{label}</a>'

    slug = match[1]
    target = OUT_DIR / f'{slug}.html'
    properties = SiteHTML(target.read_text(encoding='utf-8')).meta_properties if target.is_file() else {}
    title = properties.get('og:title', reason)
    image = properties.get('og:image', '')
    thumbnail = ''
    if re.fullmatch(r'(?:https://taxcalc\.co\.kr)?/thumbnails/[a-z0-9-]+\.(?:webp|png|jpe?g)', image):
        alt = properties.get('og:image:alt', '')
        if not alt:
            source = next((meta for meta in POSTS if meta['slug'] == slug), None)
            if source:
                draft = POST_DIR / f'{source["file"]}.md'
                if draft.is_file():
                    alt = parse_post(draft)['thumbnail_alt']
        alt = alt or fallback_alt
        if normalize_amounts:
            title = title.replace('만원', '만 원')
            alt = alt.replace('만원', '만 원')
        thumbnail = (f'<img src="{html_escape(image)}" alt="{html_escape(alt)}" '
                     'width="1200" height="630" loading="lazy" decoding="async">')
    description = f'<small>{label}</small>' if reason != title else ''
    return (f'<a class="related-card" href="{link}">{thumbnail}'
            f'<span><strong>{html_escape(title)}</strong>{description}</span></a>')


def render_post(meta: dict, parsed: dict) -> str:
    """단일 글 HTML 생성."""
    import json

    body_html = canonical_calculator_links(md_to_html(parsed["body_md"]))
    if tool := meta.get('inlineTool'):
        # Place the estimate after the first section's introductory paragraph.
        fragment = (ROOT / 'build' / 'templates' / f'{tool}.html').read_text(encoding='utf-8')
        end = body_html.index('</p>', body_html.index('</h2>')) + len('</p>')
        body_html = body_html[:end] + '\n' + fragment + body_html[end:]

    modified = meta.get('modified', meta['date'])
    existing = OUT_DIR / (meta['slug'] + '.html')
    if existing.exists():
        match = re.search(r'"dateModified"\s*:\s*"(\d{4}-\d{2}-\d{2})"', existing.read_text(encoding='utf-8'))
        if match:
            modified = max(modified, match[1])

    related_html = "\n      ".join(
        render_related_link(href, reason, meta.get('relatedImageAlt', {}).get(href, ''),
                            meta.get('normalizeRelatedAmounts', False))
        for href, reason in meta.get("related", [])
    )
    if not related_html:
        related_html = '<a href="/blog/">다른 글 더 보기</a>'

    hero_image = ""
    if meta.get("showThumbnail"):
        alt = html_escape(parsed["thumbnail_alt"] or parsed["title"])
        hero_image = f'<img src="/thumbnails/{meta["slug"]}.webp" alt="{alt}" width="1200" height="630" style="max-width:100%;height:auto">'
    return add_related_posts(PAGE_TEMPLATE.format(
        title=html_escape(parsed["title"]),
        og_title=html_escape(parsed["title"]),
        image_alt=html_escape(parsed["thumbnail_alt"] or parsed["title"]),
        hero_image=hero_image,
        breadcrumb_title=html_escape(parsed["title"][:50]),
        description=html_escape(parsed["description"]),
        keywords=html_escape(",".join(parsed["hashtags"])),
        slug=meta["slug"],
        category_label=html_escape(meta["categoryLabel"]),
        date=meta["date"],
        modified=modified,
        date_display=meta["date"].replace("-", ".") + ".",
        read_min=meta["readMin"],
        cta_href=canonical_calculator_links(meta["ctaHref"]),
        cta_label=html_escape(meta["ctaLabel"]),
        cta_heading=html_escape(meta.get("ctaHeading", "👉 지금 바로 계산해보기")),
        cta_description=html_escape(meta.get("ctaDescription", "입력만 하면 즉시 결과 확인. 회원가입 없이 무료로 이용 가능합니다.")),
        body_html=body_html,
        related_html=related_html,
        related_heading=html_escape(meta.get("relatedHeading", "🔗 관련 계산기")),
        headline_json=json.dumps(parsed["title"], ensure_ascii=False),
        description_json=json.dumps(parsed["description"], ensure_ascii=False),
        title_json=json.dumps(parsed["title"][:50], ensure_ascii=False),
        category_label_json=json.dumps(meta["categoryLabel"], ensure_ascii=False),
    ), meta["slug"])


# ---------------------------------------------------------------------------
# 인덱스 (목록) 페이지 재생성
# ---------------------------------------------------------------------------

INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="ko">
<head>
  <script defer src="/js/analytics.js?v=1"></script>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="세금계산기 블로그 - 부동산·자동차·소득·금융 세금에 대한 실전 가이드와 절세 팁을 정리합니다. 2026년 최신 세율 기준.">
  <meta name="keywords" content="세금계산기 블로그,세금 가이드,절세 팁,취득세,양도세,종합소득세,2026년 세금">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="https://taxcalc.co.kr/blog/">
  <link rel="alternate" type="application/rss+xml" title="세금계산기 새 글" href="/rss.xml">
  <link rel="icon" type="image/svg+xml" href="/favicon.svg">
  <meta name="google-adsense-account" content="ca-pub-2792604427181547">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-2792604427181547" crossorigin="anonymous"></script>
  <title>블로그 | 세금계산기</title>

  <meta property="og:type" content="website">
  <meta property="og:site_name" content="세금계산기">
  <meta property="og:title" content="세금계산기 블로그 — 실전 절세 가이드">
  <meta property="og:description" content="부동산·자동차·소득·금융 세금에 대한 실전 가이드와 절세 팁을 정리합니다.">
  <meta property="og:url" content="https://taxcalc.co.kr/blog/">
  <meta property="og:image" content="https://taxcalc.co.kr/og-image.png">
  <meta property="og:locale" content="ko_KR">

  <script type="application/ld+json">
{blog_jsonld}
  </script>

  <link rel="preconnect" href="https://cdn.jsdelivr.net">
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css">
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{ font-family: 'Pretendard', -apple-system, sans-serif; background: #f8f9fa; color: #1f2937; line-height: 1.7; }}
    .top-bar {{ background: #2563EB; padding: 14px 24px; display: flex; align-items: center; gap: 12px; }}
    .top-bar a {{ color: white; text-decoration: none; font-size: 18px; font-weight: 700; display: flex; align-items: center; gap: 10px; }}
    .top-bar .logo-mark {{ width: 34px; height: 34px; background: white; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 900; color: #2563EB; }}
    .breadcrumb {{ background: #eef2ff; padding: 10px 24px; font-size: 13px; color: #4338ca; }}
    .breadcrumb a {{ color: #4338ca; text-decoration: none; }}
    .breadcrumb a:hover {{ text-decoration: underline; }}
    .container {{ max-width: 820px; margin: 0 auto; padding: 48px 20px 80px; }}
    .hero {{ background: linear-gradient(135deg, #2563EB 0%, #1E3A8A 100%); color: white; padding: 36px 32px; border-radius: 16px; margin-bottom: 36px; }}
    .hero h1 {{ font-size: 28px; font-weight: 800; margin-bottom: 10px; letter-spacing: -0.5px; }}
    .hero p {{ font-size: 15.5px; opacity: 0.95; margin: 0; }}
    .topic-guides {{ margin: 0 0 24px; }}
    .topic-guides > h2 {{ margin-bottom: 12px; font-size: 20px; }}
    .topic-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr)); gap: 12px; }}
    .topic-group {{ padding: 14px 16px; background: white; color: #1f2937; border: 1px solid #e5e7eb; border-radius: 12px; }}
    .topic-group h3 {{ margin-bottom: 8px; font-size: 15px; }}
    .topic-group ul {{ padding-left: 20px; margin: 0; }}
    .topic-group a {{ display: inline-block; padding: 3px 0; color: #1d4ed8; }}
    .filter-bar {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 20px; padding: 14px 16px; background: white; border: 1px solid #e5e7eb; border-radius: 12px; }}
    .filter-chip {{ background: #f3f4f6; color: #4b5563; border: 1px solid transparent; padding: 7px 14px; border-radius: 20px; font-size: 13.5px; font-weight: 600; cursor: pointer; transition: all 0.15s; font-family: inherit; }}
    .filter-chip:hover {{ background: #e5e7eb; }}
    .filter-chip.active {{ background: #2563EB; color: white; border-color: #2563EB; }}
    .filter-count {{ margin-left: auto; align-self: center; font-size: 12.5px; color: #6b7280; }}
    .post-list {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); gap: 20px; }}
    .post-card {{ background: white; border: 1px solid #e5e7eb; border-radius: 12px; overflow: hidden; transition: transform 0.15s, box-shadow 0.15s; display: flex; flex-direction: column; }}
    .post-card:hover {{ transform: translateY(-2px); box-shadow: 0 6px 18px rgba(0,0,0,0.06); }}
    .post-thumb {{ display: block; aspect-ratio: 1200/630; overflow: hidden; background: #eef2ff; }}
    .post-thumb img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
    .post-body {{ padding: 18px 22px 22px; }}
    .post-meta {{ display: flex; gap: 12px; align-items: center; flex-wrap: wrap; font-size: 12.5px; color: #6b7280; margin-bottom: 10px; }}
    .post-meta .tag {{ background: #eef2ff; color: #4338ca; padding: 2px 9px; border-radius: 6px; font-weight: 600; }}
    .post-card h2 {{ margin: 0 0 8px; }}
    .post-card h2 a {{ font-size: 19px; font-weight: 700; color: #111827; text-decoration: none; line-height: 1.45; }}
    .post-card h2 a:hover {{ color: #2563EB; }}
    .post-card .excerpt {{ font-size: 14.5px; color: #4b5563; line-height: 1.7; margin: 0; }}
    .archive {{ margin-top: 36px; scroll-margin-top: 16px; }}
    .archive h2 {{ margin-bottom: 14px; font-size: 21px; }}
    .archive-search {{ font: inherit; color: #111827; padding: 10px 14px; border: 1px solid #cbd5e1; border-radius: 10px; width: 100%; }}
    .archive-list {{ list-style: none; padding: 0; margin: 0; background: white; border-radius: 12px; }}
    .archive-list a {{ display: grid; grid-template-columns: 6em 1fr; gap: 10px; padding: 14px; border-bottom: 1px solid #e5e7eb; color: #1e293b; text-decoration: none; line-height: 1.55; overflow-wrap: anywhere; }}
    .archive-list time {{ color: #475569; font-size: 13px; padding-top: 2px; }}
    .archive-list a:hover, .archive-list a:focus {{ color: #1d4ed8; text-decoration: underline; }}
    .archive-list[hidden], .filter-bar[hidden] {{ display: none; }}
    .hero a {{ display: inline-block; margin-top: 16px; color: white; text-underline-offset: 4px; }}
    @media (max-width: 560px) {{
      .archive-list a {{ grid-template-columns: 1fr; gap: 3px; }}
    }}
    .back-link {{ display: inline-flex; align-items: center; gap: 6px; margin-top: 36px; padding: 12px 24px; background: #2563EB; color: white; border-radius: 8px; text-decoration: none; font-weight: 600; font-size: 15px; }}
    .back-link:hover {{ background: #1d4ed8; }}
    footer {{ background: #111827; color: #9ca3af; padding: 32px 24px; text-align: center; font-size: 13px; margin-top: 60px; }}
    footer a {{ color: #d1d5db; text-decoration: none; margin: 0 8px; }}
    footer a:hover {{ color: white; }}
    @media (max-width: 640px) {{
      .hero h1 {{ font-size: 22px; }}
      .hero {{ padding: 28px 22px; }}
    }}
  </style>
</head>
<body>
  <div class="top-bar">
    <a href="/">
      <div class="logo-mark">₩</div>
      세금계산기
    </a>
  </div>

  <nav class="breadcrumb" aria-label="breadcrumb">
    <a href="/">홈</a> &rsaquo;
    <span>블로그</span>
  </nav>

  <div class="container">
    <div class="hero">
      <h1>세금계산기 블로그</h1>
      <p>부동산·자동차·소득·금융 세금에 대한 실전 가이드와 절세 팁을 정리합니다. 2026년 최신 세율 기준.</p>
      <a href="#archive">전체 {total_count}편에서 찾기 ↓</a>
    </div>

{topic_guides}

    <div class="post-list" id="post-list" aria-label="최신 글">
{post_cards}
    </div>

    <section class="archive" id="archive" aria-labelledby="archive-title">
      <h2 id="archive-title">전체 글</h2>
      <div class="filter-bar" hidden>
        <input type="search" class="archive-search" placeholder="글 제목 검색" aria-label="글 제목 검색">
{filter_chips}
        <span class="filter-count" id="filter-count" role="status">전체 {total_count}개</span>
      </div>
      <ul class="archive-list">
{archive_links}
      </ul>
      <p id="empty-filter" hidden>일치하는 글이 없습니다. 검색어나 분야를 바꿔 보세요.</p>
      <a class="back-link" href="#archive">전체 글 검색으로 ↑</a>
    </section>
    <a href="/" class="back-link">← 세금계산기로 돌아가기</a>

  <script>
    (function () {{
      const controls = document.querySelector('.filter-bar');
      const search = controls.querySelector('input');
      const chips = controls.querySelectorAll('.filter-chip');
      const rows = document.querySelectorAll('.archive-list li');
      let filter = 'all';
      const normalize = value => value.toLowerCase().replace(/\\s+/g, '');
      function render() {{
        const query = normalize(search.value);
        let count = 0;
        rows.forEach(row => {{
          row.hidden = (filter !== 'all' && row.dataset.category !== filter)
            || !normalize(row.querySelector('span').textContent).includes(query);
          if (!row.hidden) count++;
        }});
        document.getElementById('filter-count').textContent = count + '개 글';
        document.getElementById('empty-filter').hidden = count !== 0;
      }}
      chips.forEach(chip => chip.addEventListener('click', () => {{
        filter = chip.dataset.filter;
        chips.forEach(item => {{
          item.classList.toggle('active', item === chip);
          item.setAttribute('aria-pressed', String(item === chip));
        }});
        render();
      }}));
      search.addEventListener('input', render);
      controls.hidden = false;
      render();
    }})();
  </script>
  </div>

  <footer>
    <div>© 2026 세금계산기 (taxcalc.co.kr) · 모든 계산은 참고용입니다</div>
    <div style="margin-top:10px">
      <a href="/">홈</a> &middot;
      <a href="/blog/">블로그</a> &middot;
      <a href="/about.html">사이트 소개</a> &middot;
      <a href="/privacy.html">개인정보처리방침</a> &middot;
      <a href="/contact.html">문의하기</a>
    </div>
  </footer>
</body>
</html>
"""


def render_topic_guides(posts: list[dict]) -> str:
    available = {p["meta"]["slug"] for p in posts}
    groups = []
    for topic, title, entries in BLOG_TOPICS:
        links = []
        for slug, label in entries:
            if slug not in available or not (OUT_DIR / f"{slug}.html").is_file():
                raise ValueError(f"주제별 가이드 대상 누락: {slug}")
            links.append(f'<li><a href="/blog/{slug}.html">{html_escape(label)}</a></li>')
        groups.append(f'<section class="topic-group" id="{topic}"><h3>{html_escape(title)}</h3>'
                      f'<ul>{"".join(links)}</ul></section>')
    return ('    <section class="topic-guides" aria-labelledby="topic-guides-heading">\n'
            '      <h2 id="topic-guides-heading">주제별 세금 가이드</h2>\n'
            '      <div class="topic-grid">\n        ' + '\n        '.join(groups)
            + '\n      </div>\n    </section>')


def newest_first(posts):
    # 같은 날에 등록한 글은 마지막 등록순으로 정렬한다.
    return sorted(reversed(posts), key=lambda p: p["meta"]["date"], reverse=True)


def render_feed(posts):
    """Keep the existing calculator entries and publish the latest 50 articles."""
    from datetime import datetime, timedelta, timezone
    from email.utils import format_datetime
    from xml.etree import ElementTree as xml
    from build import load_all_content

    base = "https://taxcalc.co.kr/"
    feed = xml.Element("rss", version="2.0", attrib={"xmlns:atom": "http://www.w3.org/2005/Atom"})
    channel = xml.SubElement(feed, "channel")
    xml.SubElement(channel, "title").text = "세금계산기 | 새 글과 주요 계산기"
    xml.SubElement(channel, "link").text = base
    xml.SubElement(channel, "description").text = "세금·근로·생활 경제의 최신 글과 주요 계산기를 소개합니다."
    xml.SubElement(channel, "language").text = "ko"
    xml.SubElement(channel, "atom:link", href=base + "rss.xml", rel="self", type="application/rss+xml")

    def add_item(path, title, description, published=None):
        item = xml.SubElement(channel, "item")
        xml.SubElement(item, "title").text = title
        xml.SubElement(item, "link").text = base + path
        xml.SubElement(item, "guid", isPermaLink="true").text = base + path
        xml.SubElement(item, "description").text = description
        if published:
            date = datetime.fromisoformat(published).replace(tzinfo=timezone(timedelta(hours=9)))
            xml.SubElement(item, "pubDate").text = format_datetime(date)

    for post in newest_first(posts)[:50]:
        meta, text = post["meta"], post["parsed"]
        add_item(f'blog/{meta["slug"]}.html', text["title"], text["description"], meta["date"])
    calculators = load_all_content()
    for route in ("real-estate/acquisition", "real-estate/capital-gains", "real-estate/comprehensive",
                  "vehicle/vehicle-tax", "income/salary", "income/comprehensive", "inherit/inheritance",
                  "inherit/gift", "stocks/foreign", "income/customs"):
        page = calculators[route]
        add_item(route + ".html", page["title"], page["metaDescription"])
    xml.indent(feed)
    return xml.tostring(feed, encoding="unicode", xml_declaration=True) + "\n"


def render_index(posts: list[dict]) -> str:
    import json

    # 카테고리 칩: 등장 카테고리만 노출 (안정 순서)
    cat_order = [
        ("all", "전체"),
        ("real-estate", "부동산"),
        ("finance", "금융"),
        ("labor", "근로"),
        ("business", "사업"),
        ("inherit", "상속·증여"),
        ("vehicle", "자동차"),
        ("loan", "대출"),
        ("fines", "과태료"),
        ("income", "소득·세금"),
        ("other", "생활 경제"),
        ("etc", "기타"),
    ]
    present = {p["meta"]["category"] for p in posts}
    chips_html = []
    missing = present.difference(dict(cat_order))
    if missing:
        raise ValueError(f"목록 필터가 없는 카테고리: {sorted(missing)}")
    for cid, label in cat_order:
        if cid != "all" and cid not in present:
            continue
        active = " active" if cid == "all" else ""
        aria = "true" if cid == "all" else "false"
        chips_html.append(
            f'      <button class="filter-chip{active}" data-filter="{cid}" type="button" aria-pressed="{aria}">{label}</button>'
        )

    # 카드: 날짜 내림차순 정렬
    posts_sorted = newest_first(posts)
    cards_html = []
    archive = []
    for p in posts_sorted:
        meta = p["meta"]
        archive.append(
            f'        <li data-category="{meta["category"]}"><a href="/blog/{meta["slug"]}.html">'
            f'<time datetime="{meta["date"]}">{meta["date"]}</time>'
            f'<span>{html_escape(p["parsed"]["title"])}</span></a></li>'
        )
    for p in posts_sorted[:6]:
        meta = p["meta"]
        parsed = p["parsed"]
        excerpt = make_excerpt(parsed["description"])
        cards_html.append(f'''      <article class="post-card" data-category="{meta['category']}">
        <a class="post-thumb" href="/blog/{meta['slug']}.html">
          <img src="/thumbnails/{meta['slug']}.webp" alt="{html_escape(parsed['thumbnail_alt'] or parsed['title'])}" width="1200" height="630" loading="lazy">
        </a>
        <div class="post-body">
          <div class="post-meta">
            <span class="tag">{html_escape(meta['categoryLabel'])}</span>
            <span>{meta['date'].replace('-', '년 ', 1).replace('-', '월 ') + '일'}</span>
            <span>&middot; {meta['readMin']}분</span>
          </div>
          <h2><a href="/blog/{meta['slug']}.html">{html_escape(parsed['title'])}</a></h2>
          <p class="excerpt">{html_escape(excerpt)}</p>
        </div>
      </article>''')

    # JSON-LD blog 스키마
    blog_jsonld = {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": "세금계산기 블로그",
        "url": "https://taxcalc.co.kr/blog/",
        "description": "부동산·자동차·소득·금융 세금에 대한 실전 가이드와 절세 팁",
        "publisher": {
            "@type": "Organization",
            "name": "세금계산기",
            "url": "https://taxcalc.co.kr/",
        },
        "blogPost": [
            {
                "@type": "BlogPosting",
                "headline": p["parsed"]["title"],
                "url": f"https://taxcalc.co.kr/blog/{p['meta']['slug']}.html",
                "datePublished": p["meta"]["date"],
                "image": f"https://taxcalc.co.kr/thumbnails/{p['meta']['slug']}.webp",
            }
            for p in posts_sorted[:6]
        ],
    }
    jsonld_str = json.dumps(blog_jsonld, ensure_ascii=False, indent=2)

    return INDEX_TEMPLATE.format(
        topic_guides=render_topic_guides(posts),
        filter_chips="\n".join(chips_html),
        total_count=len(posts_sorted),
        archive_links="\n".join(archive),
        post_cards="\n".join(cards_html),
        blog_jsonld=jsonld_str,
    )


# ---------------------------------------------------------------------------
# 메인
# ---------------------------------------------------------------------------

def update_homepage_latest(posts):
    from site_html import SiteHTML

    path = ROOT / 'index.html'
    source = path.read_text(encoding='utf-8')
    old = SiteHTML(source).elements['site-latest-posts']
    cards = []
    for post in sorted(reversed(posts), key=lambda p: p['meta']['date'], reverse=True)[:3]:
        meta, parsed = post['meta'], post['parsed']
        if not (OUT_DIR / (meta['slug'] + '.html')).exists():
            continue
        cards.append(f'''<article class="site-blog-card">
        <a class="site-blog-thumb" href="/blog/{meta['slug']}.html"><img src="/thumbnails/{meta['slug']}.webp" alt="{html_escape(parsed['thumbnail_alt'] or parsed['title'])}" width="1200" height="630" loading="lazy"></a>
        <h3><a href="/blog/{meta['slug']}.html">{html_escape(parsed['title'])}</a></h3>
        <p>{html_escape(make_excerpt(parsed['description']))}</p>
        <span class="site-blog-meta">{meta['date'].replace('-', '.')} · {meta['readMin']}분</span>
      </article>''')
    new = '<div class="site-blog-grid" id="site-latest-posts">\n' + '\n'.join(cards) + '\n    </div>'
    path.write_text(source.replace(old, new, 1), encoding='utf-8', newline='\n')


def main() -> int:
    if not POST_DIR.exists():
        print(f"[!] 원고 디렉터리 없음: {POST_DIR}")
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    if '--related-only' in sys.argv:
        for meta in POSTS:
            path = OUT_DIR / f"{meta['slug']}.html"
            original = path.read_text(encoding="utf-8")
            updated = add_related_posts(original, meta['slug'])
            if updated != original:
                path.write_text(updated, encoding="utf-8", newline='\n')
                print(f"  ✓ 관련 글 추가: {meta['slug']}")
        return 0

    processed = []
    only = set(sys.argv[sys.argv.index('--only') + 1].split(',')) if '--only' in sys.argv else None
    for meta in POSTS:
        md_path = POST_DIR / f"{meta['file']}.md"
        if not md_path.exists():
            print(f"[!] 원고 누락: {md_path.name}")
            continue
        try:
            parsed = parse_post(md_path)
        except ValueError as e:
            print(f"[!] 파싱 오류 — {e}")
            continue

        processed.append({"meta": meta, "parsed": parsed})

        if '--index-only' in sys.argv or (only is not None and meta['slug'] not in only):
            continue

        if meta.get("customHtml"):
            path = OUT_DIR / f"{meta['slug']}.html"
            original = path.read_text(encoding="utf-8")
            updated = add_related_posts(original, meta['slug'])
            if updated != original:
                path.write_text(updated, encoding="utf-8", newline='\n')
            print(f"  · {meta['slug']:30s} (custom HTML, 관련 글만 확인)")
            continue

        html = render_post(meta, parsed)
        out_path = OUT_DIR / f"{meta['slug']}.html"
        out_path.write_text(html, encoding="utf-8", newline='\n')
        print(f"  ✓ {out_path.relative_to(ROOT)}  (FAQ/H2 자동변환)")

    # 인덱스 재생성
    if len(processed) != len(POSTS):
        print("[!] 원고 누락 또는 파싱 오류로 목록과 RSS 갱신을 중단했습니다.")
        return 1
    index_html = render_index(processed)
    (ROOT / "rss.xml").write_text(render_feed(processed), encoding="utf-8", newline="\n")
    INDEX_PATH.write_text(index_html, encoding="utf-8", newline='\n')
    update_homepage_latest(processed)
    print(f"\n▶ blog/index.html 재생성 — 총 {len(processed)}편")
    print(f"▶ 빌드 완료")
    return 0


if __name__ == "__main__":
    sys.exit(main())
