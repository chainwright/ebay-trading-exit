# eBay Trading API exit check

eBay is switching off every Trading API call and every Post-Order API method [by 30 June 2027](https://developer.ebay.com/updates/newsletter/q4_2026). This script reads your code and lists the calls you still make, with the file and line, the date, and what eBay says to use instead.

It's one Python file with no dependencies (3.9 or newer). It doesn't send anything anywhere, and it doesn't need your eBay keys.

```
curl -O https://raw.githubusercontent.com/chainwright/ebay-trading-exit/main/ebay_trading_exit.py
python3 ebay_trading_exit.py path/to/your/code
```

This is a piece of what it says about [an open PHP project](https://github.com/davidtsadler/ebay-sdk-examples):

```
80 files read.

UploadSiteHostedPictures  [gone 2026-09-30]
  now: trading/08-upload-picture-to-ebay-picture-service.php:51, trading/08-upload-picture-to-ebay-picture-service.php:73
  to:  createImageFromFile and createImageFromUrl, Media API

AddItems  [2027-06-30]
  now: trading/23-add-items.php:64, trading/23-add-items.php:193
  to:  createListing once per listing, Listing API, or the Sell Feed API
  mind: createListing makes one listing per operation
```

Calls marked `gone` are already switched off. `by 2027-06-30` means eBay's newsletter covers the call, but the [status page](https://developer.ebay.com/updates/api-deprecation-status) had no line of its own for it when I read it on 30 December 2026.

It also points at things that pass today and change after the move. The one I'd look at first is SKUs. The Trading API usually lets two listings share one, and the new Listing API refuses the second with `LSTNG_SKU_IN_USE`, even if the listings are on different eBay sites. There's a temporary switch for that, and eBay plans to remove it.

What else changes with the move, in plain words: [What breaks in your own code](https://dev.to/automate_ai/ebay-turns-off-the-trading-api-by-june-30-2027-what-breaks-in-your-own-code-2c0b).

## What it can miss

It reads every text file, including scripts with no extension. It skips `vendor`, `node_modules`, `dist` and `build`, and tells you about any file over 3 MB it didn't open.

It reads names, it doesn't run your code. A call name put together from pieces at run time won't be found. If it sees code that talks to the Trading API and can't find a single call name, it says so and shows you where to look, instead of telling you there's nothing to move. `AddItem` and `GetOrders` are also names a shop would use for its own functions, so when nothing nearby confirms it's eBay, they go in a separate list at the end for you to look at.

I ran it on 16 open projects in PHP, Python, Ruby, Java, JavaScript, TypeScript and Go and compared it with a plain text search for the same names. That's how I found that it used to miss Ruby, where the same call is written `ebay.get_item`. It reads that now.

`--json` prints the same thing for a script. The exit code is 0 if there's nothing to move, 1 if there is or if it can't tell, 2 if something is already switched off, 3 if it found nothing to read, so a wrong path never looks clean.

```
python3 test_ebay_trading_exit.py
```

MIT license. Not affiliated with eBay. If a line in the table is out of date, open an issue and I'll fix it.
