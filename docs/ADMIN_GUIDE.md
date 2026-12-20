# Gold Rogers Admin Guide

Open the admin at `/admin/` (or the path configured by `ADMIN_URL`) and sign in with your staff account. The **Appearance**, **Pages**, **Shop**, **Services**, **Orders and Quotes**, and **Emails and Redirects** groups contain the main editing tools.

## 1. Change the site theme or colours

1. Open **Appearance → Themes**.
2. Select a theme to preview or edit. Each theme uses separate dark and light palettes.
3. Use a colour picker or enter a six-digit hex colour in the palette fields.
4. Choose fonts, button style, corner roundness, and sidebar sizing as needed.
5. Use **Preview** to check the theme on the public site. Preview links are for signed-in staff.
6. To publish the theme, select it in the list and choose **Activate selected theme** from the actions menu.

## 2. Upload an image or video

1. Open **Appearance → Media Library** and choose **Add media library item**.
2. Give the file a clear title and select whether it is an image or video.
3. Upload JPG, PNG, WebP, SVG, or GIF images. Raster images are converted to WebP and resized variants are generated.
4. For videos, upload an MP4 or WebM file and select an image for its poster. Videos must stay within the maximum in **Site Settings**.
5. Add useful alt text for images. The preview and file URL appear after saving.

## 3. Set a page or section background

1. Open **Pages** and edit the page.
2. Expand **Hero background**, select the background type, then choose its colour, gradient, media, position, overlay, or glass settings.
3. Use the **Sections** inline to select a section and expand **Display and background**.
4. Save the page. A video plays only in the hero, only when motion/data-saving settings permit, and pauses when it leaves view.

## 4. Set a card background or colour

1. Open **Pages**, edit the page, then edit a card in the section's inline list (or open **Cards**).
2. Set its background type and media, or enter optional card, text, and border colour overrides.
3. Choose a hover effect and card size, then save.

## 5. Add or reorder sections and cards

1. Edit a page and use the **Sections** inline to add a content block.
2. Choose a section type, enter its text, visibility, layout and background options, then add cards if the type supports them.
3. Drag the sortable handle to change section order. Drag card handles to reorder cards.
4. Save the page. Use **View on site** to confirm the result.

## 6. Edit menus and the sidebar

1. Open **Appearance → Menus**.
2. Add or edit a sidebar, footer, or top-bar item.
3. Choose a page, category, product, WhatsApp link, or custom URL; set the label, icon, group, badge, and optional parent item.
4. Save and drag items to set their order. The Shop menu can automatically list active categories; switch this off in **Site Settings** if you prefer manual links.

## 7. Edit text on a page

1. Open **Pages** and choose the page.
2. Edit the hero title, supporting text, buttons, and the ordered section/card content.
3. Use basic formatting in text fields; displayed rich text is cleaned for safety.
4. To change common interface wording, open **Site Settings** and update the optional labels JSON values.

## 8. Add a product and photos

1. Open **Shop → Categories** and create or activate a category.
2. Open **Shop → Products**, choose the category, then enter the product name, price, stock, description, and image.
3. Add gallery photos in the Product Images inline and save.
4. Use **View on site** to check the product page.

The digital categories are added by migration: Software & Apps, Productivity Templates, Dashboards & Analytics, Design Assets, Website Themes & Plugins, Ebooks & Guides, and AI Prompts & Tools. Their slugs are `software-apps`, `templates`, `dashboards`, `design-assets`, `themes-plugins`, `ebooks`, and `ai-tools`. Edit their descriptions under **Shop → Categories**.

If **Site Settings → Automatically add active product categories under Shop** is enabled, these categories also appear in the Shop sidebar dropdown. Deactivate categories or turn off that setting if the submenu should stay shorter.

For digital listings, choose **Digital product — paid** or **Digital product — free**, then enter the file, licence, supported platforms, formats, compatibility, version, file size, last-updated date, and included items. For external listings choose **Linked download** or **Affiliate item**, add an HTTPS destination and button label, and select the source. Affiliate cards display the commission disclosure and partner badge. Promotion badges are manual; only use Top Rated or Best Seller when verified.

Digital files are stored privately. For local development they go to `private-downloads/`; for Backblaze B2, set `DIGITAL_FILE_STORAGE=backblaze` and configure the B2 values in `.env` before uploading. Use a private bucket and bucket-scoped application key. Never send or commit its credentials. There is no application-level size cap for product files, but your host, proxy or storage provider may have limits.

### Digital checkout and payment review

1. Before enabling paid digital products, set `DIGITAL_PAYMENT_INSTRUCTIONS` in `.env` to the verified M-Pesa Till/Paybill instructions. Paid digital checkout stays unavailable while these instructions are blank. Never put secrets in source code or send them in chat.
2. Customers enter their email and the M-Pesa transaction code at checkout. For mixed digital/physical carts, they also select delivery or pickup and confirm the physical-order payment arrangement.
3. In **Orders**, filter for **Awaiting manual verification**. Compare the submitted transaction code and amount with the M-Pesa statement; the site does not connect to M-Pesa or verify payments automatically.
4. Select only confirmed orders and run **Verify M-Pesa payment and release downloads**. The customer receives an email with private links after the transaction is verified. The two-hour review period is a target, not an automatic guarantee.
5. To decline an unmatched payment, add an explanation to **Payment review notes**, save, then use **Reject selected unverified M-Pesa payments**. The customer is emailed the note where an email address is available.
6. Free digital listings require a customer email but no payment or delivery area; their download email is sent after checkout.

Paid and free download links expire after **7 days** and permit **5 downloads**. Use **Download grants** to audit link use and revoke access when necessary. Links are random, stored as hashes, and the private file is streamed through the application; do not make the digital bucket public or place its raw object URL on a product page. Test a real private-storage upload and email delivery in the deployment environment before launch.

The product page supports a YouTube demo URL, embedded without autoplay. The player accepts HTTPS YouTube URLs only. The optional refund-policy link can be filled after the policy page is created.

## 9. Change contact details and WhatsApp number

1. Open **Appearance → Site Settings**.
2. Update phone, WhatsApp number (country code, digits only), email, address, maps link, and opening-hours text.
3. Save. The header, contact blocks, footer, and WhatsApp links use these settings.

## 10. Turn on the announcement bar

1. Open **Site Settings**.
2. Enable **Show an announcement**, enter the message and optional link, and choose its colours.
3. Optionally set a start and end time, then save.

## 11. Preview before publishing

1. Use a page's **View on site** link to preview published content.
2. Use a theme's **Preview** link to see an unactivated theme. Only signed-in staff can see a theme preview.
3. Check both desktop and mobile layouts before sharing the public link.

## 12. Create a backup

1. From the project folder, export database content:

   ```powershell
   python manage.py dumpdata --natural-foreign --natural-primary --indent 2 > backup.json
   ```

2. Copy `backup.json` and the complete `media/` folder to secure storage. If using local digital storage, also back up `private-downloads/`; if using Backblaze, confirm the bucket and its retention settings are covered by your backup plan.
3. Restore the database with `python manage.py loaddata backup.json` and restore local uploaded files to their configured storage.

## Please avoid

- Do not upload videos larger than the configured maximum (25 MB by default); use a compressed MP4/WebM and upload a poster image.
- Prefer WebP for photos to keep pages fast on mobile connections.
- Do not edit Advanced custom CSS or Custom HTML unless you are a superuser and understand the impact.
- Do not delete media that is listed as being in use.
- Keep backups of both the database and uploaded media; the database alone does not include image/video files.
