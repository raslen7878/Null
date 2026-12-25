#!/usr/bin/env bash
# الاستعمال: ./count_lines.sh [المجلد]
# يحسب عدد ملفات cpp و hpp وعدد الأسطر متاعهم (بشكل recursive)

dir="${1:-.}"

total_files=0
total_lines=0

printf "%-8s %10s %12s\n" "النوع" "الملفات" "الأسطر"
printf "%-8s %10s %12s\n" "-----" "-------" "------"

for ext in cpp hpp; do
    files=$(find "$dir" -type f -name "*.$ext" | wc -l)
    lines=$(find "$dir" -type f -name "*.$ext" -print0 | xargs -0 -r cat | wc -l)

    printf "%-8s %10d %12d\n" ".$ext" "$files" "$lines"

    total_files=$((total_files + files))
    total_lines=$((total_lines + lines))
done

printf "%-8s %10s %12s\n" "-----" "-------" "------"
printf "%-8s %10d %12d\n" "المجموع" "$total_files" "$total_lines"

# عدد الملفات في مجلد assets
echo
if [ -d "$dir/assets" ]; then
    assets=$(find "$dir/assets" -type f | wc -l)
    echo "ملفات assets: $assets"
else
    echo "مجلد assets ما لقيتوش في: $dir"
fi
