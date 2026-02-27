# Categories, Brands, and New Arrivals Implementation Plan

## 1. Database Model Updates
- Add `category` (String) to `Product` model.
- Add `brand` (String) to `Product` model.
- Modify `create_admin_and_products()` to populate existing sample products with categories (e.g., Makeup, Skincare) and brands.

## 2. Backend Routes
- `/categories`: List all available categories.
- `/category/<category_name>`: Show products for a specific category.
- `/brands`: List all available brands.
- `/brand/<brand_name>`: Show products for a specific brand.
- `/new-arrivals`: Show newest products (ordered by ID descending).

## 3. Frontend Templates
- `categories.html`, `category_products.html`: Display categories and their items.
- `brands.html`, `brand_products.html`: Display brands and their items.
- `new_arrivals.html`: Reuse product grid but for new items.
- Update `layout.html` to link to these new routes instead of `#`.

## User Interaction Required
Currently, testing the DB change requires dropping the old `ecommerce.db` or using `ALTER TABLE` to append the columns. The easiest path for a development environment is to drop the DB and let it recreate, but this will lose the `admin` account and test orders.
**Let me know if you would like me to just recreate the database to apply these new columns.**
