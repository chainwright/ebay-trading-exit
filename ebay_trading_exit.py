#!/usr/bin/env python3
"""Find what stops working in your code when eBay switches off the Trading and Post-Order APIs.

    python3 ebay_trading_exit.py path/to/your/code [--json]

Reads files, sends nothing. Exit code: 0 nothing found, 1 something to move, 2 something eBay has already switched off, 3 nothing was read.
Source: eBay's API Deprecation Status page and Modern APIs Migration Guide, read 30 December 2026.
"""
import json, os, re, sys

END, SOON = "2027-06-30", "by 2027-06-30"   # SOON: eBay's Q4 2026 newsletter covers all Trading calls; the status page has no line for this call yet
L, O, M, N = "Listing API", "Order API", "Message API", None
CALLS = {}
def add(names, when, to, note=""):
    for n in names.split(): CALLS[n] = (when, to, note)

add("AddItem AddFixedPriceItem", END, f"createListing, {L}", "needs an idempotency key, and quantity is no longer assumed to be 1")
add("AddItems", END, f"createListing once per listing, {L}, or the Sell Feed API", "createListing makes one listing per operation")
add("VerifyAddItem VerifyAddFixedPriceItem", END, f"createListing with options=VALIDATE, {L}")
add("AddSecondChanceItem VerifyAddSecondChanceItem", END, f"createSecondChanceListing, {L}")
add("ReviseItem ReviseFixedPriceItem", END, f"updateListing, {L}", "send only what changes, but a list you send (images, item specifics) replaces the old one whole")
add("AddToItemDescription", END, f"updateListing, {L}", "text can't be appended any more, the whole description is replaced")
add("ReviseInventoryStatus", END, f"bulkUpdateInventory, {L}")
add("RelistItem RelistFixedPriceItem VerifyRelistItem", END, f"relistListing, {L}")
add("EndItem EndFixedPriceItem", END, f"endListing, {L}")
add("EndItems", END, f"endListing once per listing, {L}, or the Sell Feed API", "endListing ends one listing per operation")
add("GetSellerList GetSellerEvents", END, f"sellerListingSearch, {L}")
add("GetMyeBaySelling", SOON, f"sellerListingSearch, {L}")
add("GetItem", SOON, f"sellerListings, {L}", "doesn't return every field GetItem does: list the ones you read")
add("GetOrders", END, f"Fulfillment API for paid orders, {O} and Item Commitment API if you also read unpaid ones")
add("GetSellerTransactions", SOON, f"orders in {O}, itemCommitments for unpaid ones", "TransactionID is gone, orderLineItemId replaces it")
add("GetMessagePreferences SetMessagePreferences", SOON, N, "custom Ask Seller Question topics are gone")
add("GetItemTransactions", END, f"orders in {O}, itemCommitments, purchaseQuotes", "TransactionID is gone, orderLineItemId replaces it")
add("CompleteSale", END, "three calls: Sell Order API (paid), Fulfillment API (tracking), Feedback API (feedback)")
add("AddOrder SendInvoice", END, "createPurchaseQuote and bulkUpdatePurchaseQuotes, Purchase Quote API")
add("GetUserPreferences SetUserPreferences", END, "same names, Sell Account API v2 (REST)")
add("GetSellerDiscountProfiles GetShippingDiscountProfiles SetShippingDiscountProfiles", END, "combined shipping rules, Account API v2", "eBay's page gives 30 June in the date column and 30 January in the text: plan for January")
add("GeteBayDetails", END, "Metadata API")
add("GetStore", SOON, "getStore, Stores API"); add("SetStore SetStoreCategories GetStoreCategoryUpdateStatus GetStoreOptions", SOON, "Stores API")
add("GetTaxTable SetTaxTable", SOON, "sales tax methods, Account API v1")
add("GetUser", SOON, "user, User API"); add("GetUserContactDetails", SOON, N, "returns another user's personal data, eBay is dropping it")
add("GetAccount", SOON, "getBillingActivities, Finances API")
add("GetAllBidders GetBidderList", SOON, "Auction API"); add("GetDescriptionTemplates", SOON, N)
add("SetUserNotes", SOON, "createOrReplaceUserNote, User Note API")
add("AddMemberMessageAAQToPartner AddMemberMessageRTQ AddMemberMessagesAAQToBidder", SOON, f"sendMessage, {M}")
add("GetMyMessages GetMemberMessages", SOON, f"getConversations, {M}"); add("ReviseMyMessages DeleteMyMessages", SOON, f"bulkUpdateConversation, {M}"); add("ReviseMyMessagesFolders", SOON, N)
add("GetItemsAwaitingFeedback GetFeedback LeaveFeedback RespondToFeedback", SOON, "same names, Feedback API")
add("GetBestOffers RespondToBestOffer PlaceOffer", SOON, "Offer API"); add("GetMyeBayBuying", SOON, "Offer API, Auction API and others, by what you read")
add("GetItemShipping", SOON, "getItem, Browse API"); add("AddToWatchList RemoveFromWatchList", SOON, "Watchlist API")
add("GetNotificationPreferences SetNotificationPreferences", SOON, "Notification API", "subscriptions are by topic, not by event"); add("GetNotificationsUsage", SOON, N)
add("ConfirmIdentity FetchToken GetSessionID GetTokenStatus RevokeToken", SOON, "OAuth", "Auth'n'Auth tokens end with the Trading API")
add("UploadSiteHostedPictures", "gone 2026-09-30", "createImageFromFile and createImageFromUrl, Media API")
add("GetCategories", "gone 2026-04-15", "Taxonomy API and Metadata API"); add("GetCategoryFeatures", "gone 2026-06-04", "Metadata API")
add("GetAdFormatLeads", "gone 2026-09-21", "Leads API"); add("GetCategoryMappings", "gone 2025-06-02", "getCategoryMappings, Taxonomy API")
add("GetVeROReportStatus GetVeROReasonCodeDetails VeROReportItems", "gone 2026-02-02", "VeRO API"); add("ExtendSiteHostedPictures", "gone 2025-07-28", N)

# Things that pass today and change after the move
TRAPS = [(r"<SKU>|['\"]SKU['\"]|->SKU\b|\.SKU\b", "SKU", "one SKU on two listings becomes an error (LSTNG_SKU_IN_USE), across all eBay sites, unless you switch the check off for now"),
         (r"\beBayAuthToken\b", "eBayAuthToken", "Auth'n'Auth tokens are replaced by OAuth with scopes"),
         (r"\bAutoPay\b", "AutoPay", "ignored by eBay now, the seller no longer controls it"),
         (r"\bUseStockPhotoURLAsGallery\b|\bIncludeStockPhotoURL\b", "stock photo flags", "no equivalent: your own images win, otherwise the catalog photo is used")]

TRADING = re.compile(r"X-EBAY-API-(CALL-NAME|COMPATIBILITY-LEVEL|SITEID)|ws/api\.dll|eBLBaseComponents|\beBayAuthToken\b|ebaysdk\.trading|DTS\\eBaySDK\\Trading|eBay\.Service\.(Call|Core)|com\.ebay\.sdk|(?-i:\bEbay::(?:Api|Types|Request)|\bEbayClient(?:\.api\b|::)|\bEbayr\b|\bEbayTrad(?:er|ing)(?:\.|::))", re.I)
POST_ORDER = re.compile(r"/post-order/v\d/(\w+)", re.I)
NAMES = "|".join(sorted(CALLS, key=len, reverse=True))
SURE = re.compile(rf"(?<![\w:]):({NAMES})\b|(?<![A-Za-z])({NAMES})(?=Request\b|RequestType\b|RequestMsg\b|Call\b)|['\"<]({NAMES})['\">]|CALL-NAME\W{{1,12}}({NAMES})\b")
MAYBE = re.compile(rf"(?<![A-Za-z])({NAMES})(?![A-Za-z])")
LOWER = {n.lower(): n for n in CALLS}
SDK = re.compile(r"(?:->|\.)(" + "|".join(n[0].lower() + n[1:] for n in sorted(CALLS, key=len, reverse=True)) + r")\s*\(")
# Ruby and Perl libraries spell it ebay.get_item
SNAKE = {re.sub(r"(?<!^)(?=[A-Z])", "_", n.replace("eBay", "Ebay").replace("VeRO", "Vero").replace("AAQ", "Aaq").replace("RTQ", "Rtq").replace("ID", "Id")).lower(): n for n in CALLS}
RUBY = re.compile(r"(?:\b\w*(?:ebay|trading)\w*|\bapi|\bclient)(?:\.|->)(" + "|".join(sorted(SNAKE, key=len, reverse=True)) + r")\b(?!\s*=[^=])", re.I)
NOT_CODE = set(".md .markdown .rst .log .csv .tsv .css .scss .less .svg .map .lock .po .pot .pdf .png .jpg .jpeg .gif .webp .ico .zip .gz .tar .woff .woff2 .ttf .eot .mp3 .mp4 .so .dll .exe .pyc .class .jar .sqlite .db .dump".split())
BIG = 3_000_000
# Ordinary words for a shop's own code: count them only next to something that says eBay
COMMON = set("AddItem AddItems EndItem EndItems GetItem GetOrders GetUser GetStore SetStore GetAccount AddOrder PlaceOffer GetFeedback GetCategories FetchToken RevokeToken SendInvoice CompleteSale GetSessionID ConfirmIdentity".split())
SKIP = {".git", "node_modules", "vendor", ".venv", "venv", "__pycache__", "dist", "build"}

def files(root):
    """(path, is it part of an eBay SDK copied into the project). Scripts without an extension count too, cron jobs often have none."""
    if os.path.isfile(root): yield root, False; return
    for d, sub, names in os.walk(root):
        sub[:] = sorted(s for s in sub if s not in SKIP)
        sdk = sum(bool(re.search(r"(Request|Response)Type\.\w+$", n)) for n in names) >= 20
        for n in sorted(names):
            if os.path.splitext(n)[1].lower() not in NOT_CODE: yield os.path.join(d, n), sdk

def scan(root):
    texts, unread, sdk = [], [], 0
    for p, lib in files(root):
        if lib: sdk += 1; continue
        try:
            if not os.path.isfile(p): continue
            if os.path.getsize(p) > BIG: unread.append(f"{p}: over {BIG // 1_000_000} MB"); continue
            with open(p, "rb") as f: raw = f.read()
        except OSError as e: unread.append(f"{p}: {e.strerror}"); continue
        if b"\0" not in raw[:4096]: texts.append((os.path.relpath(p, root) if os.path.isdir(root) else p, raw.decode("utf-8", "replace")))
    calls, unsure, post, traps, talks = {}, {}, {}, {}, []
    project = sdk > 0 or any(TRADING.search(t) for _, t in texts)   # the header may live in one file and the call name in another
    for rel, text in texts:
        trading = bool(TRADING.search(text))
        if trading: talks.append(f"{rel}:{text[:TRADING.search(text).start()].count(chr(10)) + 1}")
        for i, line in enumerate(text.splitlines(), 1):
            at = f"{rel}:{i}"
            for m in POST_ORDER.finditer(line): post.setdefault(m[1].lower(), []).append(at)
            named = {next(g for g in m.groups() if g) for m in SURE.finditer(line)}
            if trading: named |= {LOWER[m[1].lower()] for m in SDK.finditer(line)}
            if project: named |= {SNAKE[m[1].lower()] for m in RUBY.finditer(line)}
            sure = {n for n in named if trading or "CALL-NAME" in line.upper() or project and (n not in COMMON or f"{n}Request" in line or RUBY.search(line))}
            for n in sure: calls.setdefault(n, []).append(at)
            for n in {m[1] for m in MAYBE.finditer(line)} - sure: unsure.setdefault(n, []).append(at)
            if trading:
                for rx, k, _ in TRAPS:
                    if re.search(rx, line): traps.setdefault(k, []).append(at)
    return dict(files=len(texts), sdk_files=sdk, calls=calls, post_order=post, traps=traps, unsure={k: v for k, v in unsure.items() if k not in calls}, unread=unread, unnamed=[] if calls else talks)

def places(v, n=3): return ", ".join(v[:n]) + (f" and {len(v) - n} more" if len(v) > n else "")

def show(r):
    order = sorted(r["calls"], key=lambda n: (not CALLS[n][0].startswith("gone"), -len(r["calls"][n]), n))
    print(f"{r['files']} files read." + (f" {r['sdk_files']} files of an eBay SDK left out: it has every call, used or not." if r["sdk_files"] else ""))
    for n in order:
        when, to, note = CALLS[n]
        print(f"\n{n}  [{when}]\n  now: {places(r['calls'][n])}\n  to:  {to or 'no replacement'}" + (f"\n  mind: {note}" if note else ""))
    for k, v in sorted(r["post_order"].items()): print(f"\nPost-Order /{k}  [{END}]\n  now: {places(v)}\n  to:  {'Cancellation API' if k == 'cancellation' else 'Return API' if k == 'return' else 'Order Inquiry API' if k == 'inquiry' else 'see the guide'}")
    if r["traps"]:
        print("\nPasses today, changes after the move:")
        for rx, k, why in TRAPS:
            if k in r["traps"]: print(f"  {k}: {why}\n    {places(r['traps'][k])}")
    if r["unsure"]: print("\nSame name as an eBay call, but nothing nearby confirms it. Look yourself:\n  " + "\n  ".join(f"{k}: {places(v, 2)}" for k, v in sorted(r["unsure"].items())))
    if r["unnamed"]: print(f"\nThis code talks to the Trading API, but I can't see which calls it makes: the name is probably put together at run time.\nStart here: {places(r['unnamed'])}")
    for u in r["unread"]: print("not read:", u)
    gone = sum(CALLS[n][0].startswith("gone") for n in order)
    print(f"\n{len(order)} Trading calls, {len(r['post_order'])} Post-Order resources." + (f" {gone} already switched off by eBay." if gone else ""))
    return 2 if gone else 1 if order or r["post_order"] or r["unnamed"] else 0

if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--json"]
    if len(a) != 1: print(__doc__, file=sys.stderr); sys.exit(3)
    if not os.path.exists(a[0]): print(f"There's no file or folder at {a[0]}", file=sys.stderr); sys.exit(3)
    r = scan(a[0])
    if not r["files"] and not r["unread"] and not r["sdk_files"]: print(f"I found no text files to read in {a[0]}, so this says nothing about your code.", file=sys.stderr); sys.exit(3)
    if "--json" in sys.argv: print(json.dumps(r, indent=1)); sys.exit(2 if any(CALLS[n][0].startswith("gone") for n in r["calls"]) else 1 if r["calls"] or r["post_order"] or r["unnamed"] else 0)
    sys.exit(show(r))
