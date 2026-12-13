"""Static information pages: About, Contact, For brands, Terms of Use, Privacy Policy, Advertising & affiliate
disclosure. Written into dist/ by seo_build.build; every page links to them from the footer.

Email addresses are forwarded by Cloudflare Email Routing to the owner's inbox (set up Dec 2026). In the HTML they are
written as data-mail="user" and filled in by a few lines of script, so bots that harvest addresses from raw HTML miss them.
"""
DOMAIN = "watchchooser.com"
UPDATED = "December 4, 2026"
PRIVACY_UPDATED = "December 13, 2026"

def mail(user, text=None):
    """An email link filled in by MAIL_JS (shows 'user [at] watchchooser.com' to non-JS readers)."""
    return f'<a data-mail="{user}" href="#">{text or f"{user} [at] {DOMAIN}"}</a>'

MAIL_JS = ('<script>document.querySelectorAll("a[data-mail]").forEach(a=>{const e=a.dataset.mail+"@"+' + f'"{DOMAIN}"'
           + ';a.href="mailto:"+e;if(a.textContent.includes("[at]"))a.textContent=e})</script>')

def _page(h1, lede, sections):
    out = [f'<main class="list-page prose"><h1>{h1}</h1>']
    if lede: out.append(f'<p class="lede">{lede}</p>')
    for title, body in sections:
        sid = title.lower().replace("&", "and").replace(" ", "-").replace(",", "").replace("'", "")
        out.append(f'<h2 id="{sid}">{title}</h2>{body}')
    out.append("</main>")
    return "".join(out) + MAIL_JS

def about():
    return ("/about/", "About Watch Chooser", "What Watch Chooser is, where its watch specs come from and how it stays independent.", _page(
        "About Watch Chooser",
        "Watch Chooser is a free tool for finding a watch by its specifications: case size, lug-to-lug, thickness, lug width, "
        "materials, movement, water resistance, price and more, across thousands of watches from hundreds of brands.",
        [("Why It Exists",
          "<p>Most watch sites let you browse one brand at a time, and the specs that decide whether a watch will actually fit and suit you "
          "are scattered across product pages in different formats. Watch Chooser puts them side by side, so you can filter, compare up to "
          "four watches and find makers you'd never have come across, from the big names to small independent microbrands.</p>"),
         ("Where the Data Comes from",
          "<p>Specs are collected from each maker's own product pages, the movement makers' published specifications and open reference "
          "data. Every watch page shows where a value came from. When a spec hasn't been published or found, the site says <i>Unknown</i> "
          "rather than guessing, and <i>N/A</i> means the attribute doesn't apply.</p>"
          "<p>The data is refreshed regularly, but makers change their ranges and prices, so always check the maker's own site before "
          "you buy. If you spot a mistake, the <b>Suggest a correction</b> button on every watch page sends it to us for review.</p>"),
         ("Independence",
          "<p>Brands can't pay to change a watch's specs or to remove a competitor. How the site earns money is explained "
          "in our <a href=\"/disclosure/\">advertising &amp; affiliate disclosure</a>; anything paid will always be labelled.</p>"),
         ("Get in Touch",
          "<p>See the <a href=\"/contact/\">contact page</a>, or <a href=\"/feedback/\">send feedback</a>. Brands, start at "
          "<a href=\"/for-brands/\">For Brands</a>.</p>")]))

def contact():
    return ("/contact/", "Contact Watch Chooser", "How to reach Watch Chooser: general questions, brands, advertising, press, privacy and legal.", _page(
        "Contact us", "We read everything. Pick the address that fits and we'll get back to you as soon as we can.",
        [("Email",
          '<ul class="contacts">'
          f'<li><b>General questions</b>: {mail("hello")}</li>'
          f'<li><b>Feedback and ideas</b>: {mail("feedback")} or the <a href="/feedback/">feedback form</a></li>'
          f'<li><b>Watch brands</b> (listings, corrections, images, partnerships): {mail("brands")}; see <a href="/for-brands/">For Brands</a></li>'
          f'<li><b>Advertising and featured placements</b>: {mail("advertising")}</li>'
          f'<li><b>Press</b>: {mail("press")}</li>'
          f'<li><b>Site problems</b>: {mail("support")}</li>'
          f'<li><b>Privacy requests</b>: {mail("privacy")}</li>'
          f'<li><b>Legal, copyright and takedown notices</b>: {mail("legal")}</li>'
          "</ul>"),
         ("Wrong Spec on a Watch?",
          "<p>The fastest fix is the <b>Suggest a correction</b> button on that watch's page. It lets you attach a source link or a "
          "document, and approved corrections go live straight away.</p>")]))

def for_brands():
    return ("/for-brands/", "For Watch Brands", "Information for watch brands: get listed, fix specs, manage images, request changes and partner with Watch Chooser.", _page(
        "For watch brands",
        f"Watch Chooser helps buyers find watches by the specs that matter to them, and that includes yours. Listing is free. "
        f"For anything below, email {mail('brands')}.",
        [("Get Your Brand Listed",
          "<p>We list brands that sell their own watches. If yours is missing, send us your website. Online stores with a standard "
          "product catalogue (Shopify, WooCommerce and similar) are easiest to read; we'll tell you if your site needs anything from you.</p>"
          "<p>We don't list retailers or marketplaces that resell other brands' watches.</p>"),
         ("Fix or Add Specs",
          "<p>Specs come from your own product pages. The best long-term fix is to publish full specs there (case diameter, lug-to-lug, "
          "thickness, lug width, movement, water resistance), so every refresh picks them up. For a quick fix, use <b>Suggest a correction</b> "
          "on the watch's page or email us a spec sheet.</p>"),
         ("Images and Product Links",
          "<p>Watch pages show your own product images and link back to your product pages, so buyers buy from you. If you'd like an "
          "image changed or removed, or a link pointed somewhere else, email us and we'll sort it out.</p>"),
         ("Remove a Watch or Your Brand",
          "<p>Discontinued models drop out at the next refresh. If you'd like a listing removed sooner, or your brand removed entirely, "
          "email us from your brand's domain and we'll handle it promptly.</p>"),
         ("Partnerships and Featured Placements",
          f"<p>We're open to affiliate programmes and clearly labelled featured placements. Email {mail('advertising')} or {mail('brands')}. "
          "Paid placements never change a watch's specs and are always marked; see our <a href=\"/disclosure/\">disclosure</a>.</p>")]))

def terms():
    return ("/terms/", "Terms of Use", "The terms that apply when you use watchchooser.com.", _page(
        "Terms of Use", f"Last updated {UPDATED}. By using watchchooser.com (the \"Site\") you agree to these terms. If you don't agree, please don't use the Site.",
        [("What the Site Is",
          "<p>Watch Chooser is an independent information service that lets you search and compare watches by their specifications. "
          "We don't sell watches and we aren't affiliated with, endorsed by or sponsored by any watch brand unless a page clearly says so.</p>"),
         ("Accuracy of Information",
          "<p>Specifications, prices and availability are collected from makers' websites and other sources and may be incomplete, out of "
          "date or wrong. Prices are the maker's list prices at the time they were collected and may not include tax, shipping or currency "
          "conversion. Everything on the Site is provided for general information only. Always confirm details with the maker or seller "
          "before you buy. Nothing on the Site is a recommendation to buy any product.</p>"),
         ("Using the Site",
          "<p>You may use the Site for your own personal, non-commercial research. You agree not to:</p><ul>"
          "<li>copy, scrape, harvest or bulk-download the Site's data or pages by automated means (search engines indexing the Site in "
          "line with our robots.txt are welcome);</li><li>republish or sell the Site's compiled data;</li>"
          "<li>interfere with the Site's operation, security or other users, or try to get around rate limits or access controls;</li>"
          "<li>submit anything unlawful, misleading, infringing, harmful or spam.</li></ul>"),
         ("Corrections and Other Submissions",
          "<p>When you suggest a correction or send us feedback, you confirm that what you send is accurate to the best of your knowledge "
          "and that you have the right to share it. You give us a free, worldwide, non-exclusive, perpetual licence to use, edit and "
          "publish it on the Site. We review submissions and may accept, edit or reject them at our discretion.</p>"),
         ("Intellectual Property",
          "<p>The Site's design, text, code and its compilation and organisation of data belong to Watch Chooser. Brand names, logos, "
          "product names and product images belong to their respective owners and are shown only to identify the products and link to "
          "their makers.</p>"
          f"<p>If you believe something on the Site infringes your rights, email {mail('legal')} with the page address, what the work is, "
          "your contact details and a statement that you are the owner or authorised to act for the owner. We'll review it and remove or "
          "change the material where appropriate.</p>"),
         ("Links, Advertising and Affiliate Links",
          "<p>The Site links to makers' and other third-party websites, which we don't control and aren't responsible for. Some links or "
          "placements may earn us a commission or be paid for; see our <a href=\"/disclosure/\">advertising &amp; affiliate disclosure</a>. "
          "Any purchase you make is between you and the seller.</p>"),
         ("Disclaimer of Warranties",
          "<p>The Site is provided \"as is\" and \"as available\", without warranties of any kind, express or implied, including "
          "accuracy, fitness for a particular purpose and non-infringement. We don't promise the Site will be uninterrupted or error-free.</p>"),
         ("Limitation of Liability",
          "<p>To the fullest extent the law allows, Watch Chooser won't be liable for any indirect, incidental, special, consequential or "
          "punitive damages, or for any loss arising from your use of the Site or reliance on its information, including any purchase "
          "decision. Our total liability for any claim relating to the Site is limited to US$50. Some jurisdictions don't allow some of "
          "these limits, so they may not apply to you.</p>"),
         ("Changes and Termination",
          "<p>We may change or discontinue any part of the Site, or these terms, at any time. The date at the top shows the latest version; "
          "continuing to use the Site after a change means you accept it. We may block access for anyone who breaks these terms.</p>"),
         ("Governing Law",
          "<p>These terms are governed by the laws of the State of California, USA, without regard to conflict-of-law rules. Any dispute "
          "will be handled in the state or federal courts located in Los Angeles County, California, unless the law where you live "
          "requires otherwise.</p>"),
         ("Contact",
          f"<p>Questions about these terms: {mail('legal')}.</p>")]))

def privacy():
    return ("/privacy/", "Privacy Policy", "How watchchooser.com handles personal information.", _page(
        "Privacy Policy", f"Last updated {PRIVACY_UPDATED}. Watch Chooser collects as little personal information as it can. This policy explains what we do collect, why, and your choices.",
        [("What We Collect",
          "<ul>"
          "<li><b>Corrections you submit.</b> The watch, the attribute, the value you suggest, your source link, any notes and any file "
          "you attach, and an email address only if you choose to give one. We also store a one-way, salted hash of your IP address, used "
          "only to limit how many submissions can be made per day; we don't store the IP address itself.</li>"
          "<li><b>Emails you send us.</b> If you email us, including through the feedback form, which opens your own email app, we receive "
          "your email address and whatever you write.</li>"
          "<li><b>Your compare list.</b> The watches you add to Compare are kept in your own browser's local storage. They never leave "
          "your device and we can't see them.</li>"
          "<li><b>Technical data.</b> Our host, Cloudflare, processes standard request data (such as IP address, browser type and the "
          "pages requested) to deliver the Site and protect it from abuse. If a bot check is shown on the corrections form, it is "
          "provided by Cloudflare Turnstile.</li></ul>"
          "<p>With your consent we use Google Analytics (Google LLC) to count visits and see which pages are useful. It sets cookies and "
          "receives your IP address (shortened) and page views. We only load it after you press Accept, and we don't load it if your browser sends a Global Privacy Control or Do Not Track signal. "
          "<button type=\"button\" onclick=\"window.wcConsentReset&&wcConsentReset()\">Change your analytics choice</button></p>"
          "<p>Analytics data is not used to show you ads. Advertising is covered in the next section.</p>"),
         ("Advertising and Cookies",
          "<p>This site uses Google AdSense to show ads. Google and other third-party vendors use cookies and similar technologies, "
          "and receive information such as your IP address and the page you are on, to serve ads based on your visits to this and other "
          "websites, to limit how often you see an ad and to prevent fraud.</p>"
          "<p>You can turn off personalised advertising in <a href=\"https://adssettings.google.com/\" rel=\"noopener\">Google's Ads Settings</a>, "
          "or opt out of many vendors at <a href=\"https://www.aboutads.info/choices/\" rel=\"noopener\">aboutads.info</a>. "
          "<a href=\"https://policies.google.com/technologies/partner-sites\" rel=\"noopener\">How Google uses information from sites that use its services</a>. "
          "If your browser sends a Global Privacy Control or Do Not Track signal, we ask Google for non-personalised ads only. "
          "Visitors in the EEA, the UK and Switzerland are asked for their consent by Google's consent message where it is required.</p>"),
         ("How We Use It",
          "<p>To review and publish corrections, reply to you, run and secure the Site, and prevent spam and abuse. Published corrections "
          "show the corrected value and its source, never your email address.</p>"),
         ("Sharing",
          "<p>We don't sell or rent personal information for money. Showing personalised Google ads may count as sharing under California law; see Advertising and Cookies above for how to opt out. We use service "
          "providers who process data on our behalf to run the Site: Cloudflare (hosting, database, file storage, email forwarding, bot "
          "protection) and Google (our inbox, analytics and advertising). We may disclose information if the law requires it or to protect the Site and its users.</p>"),
         ("How Long We Keep It",
          "<p>Correction submissions are kept as the record of why a value changed. Attachments and email addresses are deleted on request, "
          "or once they are no longer needed. Emails are kept as long as needed to deal with your message.</p>"),
         ("Your Choices and Rights",
          f"<p>You can ask to see, correct or delete personal information we hold about you by emailing {mail('privacy')}. We'll respond "
          "within 30 days. California residents have these rights under the CCPA, and we won't treat you differently for using them. "
          "You can clear your compare list at any time by clearing your browser's site data.</p>"
          "<p><b>Do Not Track:</b> with a Do Not Track or Global Privacy Control signal we don't load analytics, and we ask for non-personalised ads.</p>"),
         ("Children",
          "<p>The Site isn't aimed at children under 13 and we don't knowingly collect their personal information. If you think a child "
          f"has sent us information, email {mail('privacy')} and we'll delete it.</p>"),
         ("Other Websites",
          "<p>Links to makers and other sites take you to websites with their own privacy policies, which we don't control.</p>"),
         ("Changes",
          "<p>We'll post any changes here and update the date at the top.</p>"),
         ("Contact", f"<p>{mail('privacy')}</p>")]))

def disclosure():
    return ("/disclosure/", "Advertising & Affiliate Disclosure", "How Watch Chooser may earn money, and how paid content is labelled.", _page(
        "Advertising & affiliate disclosure", f"Last updated {UPDATED}. Watch Chooser is free to use. To keep it running we may earn money in the ways below, and we'll always tell you when we do.",
        [("Affiliate Links",
          "<p>Some links to brands or retailers may be affiliate links. If you buy after clicking one, we may earn a commission at no extra "
          "cost to you. Affiliate links never change a watch's specifications.</p>"),
         ("Featured Placements and Advertising",
          "<p>Brands may pay for a featured placement, and the Site shows advertising through Google AdSense. Anything paid for is clearly labelled as "
          "<i>Sponsored</i>, <i>Featured</i> or <i>Ad</i>. A brand can't pay to change its specs, to change another brand's listing, or to "
          "have anything removed.</p>"),
         ("Our Data",
          "<p>Specs come from makers' own pages and published reference data, with sources shown on each watch. Corrections are reviewed "
          "on their evidence, whoever sends them.</p>"),
         ("Questions", f"<p>{mail('advertising')}</p>")]))

ALL = [about, contact, for_brands, terms, privacy, disclosure]
PATHS = ["/about/", "/contact/", "/for-brands/", "/terms/", "/privacy/", "/disclosure/"]

# Footer used on every page (generated pages via seo_build.FOOT, and index.html / watch.html / compare.html).
FOOTER_LINKS = ('<nav class="footnav" aria-label="Footer"><a href="/about/">About</a><a href="/guides/">Guides</a><a href="/for-brands/">For Brands</a><a href="/stats/">Statistics</a><a href="/contact/">Contact</a><a href="/feedback/">Feedback</a><a href="/terms/">Terms</a><a href="/privacy/">Privacy</a><a href="/disclosure/">Ad &amp; Affiliate Disclosure</a></nav><p class="copy">© 2026 Watch Chooser. Brand names, logos and product images belong to their owners.</p>')
FOOTER_CSS = (".footnav{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px 24px;margin:16px 0 8px;font:13px system-ui,sans-serif}"
              ".footnav h4{margin:0 0 6px;font:600 11px system-ui,sans-serif;text-transform:uppercase;letter-spacing:1px;color:var(--mut)}"
              ".footnav a{display:block;padding:3px 0;color:var(--acc);text-decoration:none}.footnav a:hover{text-decoration:underline}"
              ".copy{margin:10px 0 0;font:12px system-ui,sans-serif;color:var(--mut)}"
              ".prose{max-width:760px}.prose h2{font:600 20px Georgia,serif;margin:26px 0 8px}.prose p,.prose li{font:15px/1.6 system-ui,sans-serif}"
              ".prose ul{padding-left:20px}.contacts{list-style:none;padding:0}.contacts li{padding:5px 0}")
