package com.whiteeorangee.banjir.search;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.regex.Pattern;

/** Compares what someone typed with the name of a place and the area it is in. */
record PlaceName(List<String> name, List<String> area) {

    static final int NO_MATCH = -1;

    private static final Pattern WORD = Pattern.compile("[\\p{L}]+|\\d+");
    private static final Pattern HOUSE =
            Pattern.compile("\\b(no|nomor|blok|rt|rw)\\b[. ]*[a-z]{0,2}\\d*([/-]\\w+)*", Pattern.CASE_INSENSITIVE);
    /** Words that people add or leave out freely. */
    private static final Set<String> OPTIONAL = Set.of(
            "perumahan",
            "perum",
            "komplek",
            "kompleks",
            "komp",
            "cluster",
            "the",
            "jalan",
            "jl",
            "jln",
            "kelurahan",
            "kel",
            "kecamatan",
            "kec",
            "kabupaten",
            "kab",
            "kota",
            "di",
            "dan",
            "indonesia");

    private static final Map<String, String> ROMAN =
            Map.of("ii", "2", "iii", "3", "iv", "4", "v", "5", "vi", "6", "vii", "7", "viii", "8", "ix", "9");

    static PlaceName of(String name, String area) {
        return new PlaceName(words(name), words(area));
    }

    /** The words that a place must have. "Perumahan Citra Garden III Blok A2 no. 5" gives citra, garden, 3. */
    static List<String> wanted(String typed) {
        List<String> all = words(HOUSE.matcher(typed).replaceAll(" "));
        List<String> needed = all.stream().filter(w -> !OPTIONAL.contains(w)).toList();
        return needed.isEmpty() ? all : needed;
    }

    /** Higher is better. Every word must be in the name or the area, and at least one in the name. */
    int score(List<String> wanted) {
        int inName = 0, score = 0;
        for (String word : wanted) {
            if (name.contains(word)) {
                inName++;
                score += 6;
            } else if (startsOne(name, word)) {
                inName++;
                score += 4;
            } else if (startsOne(area, word)
                    || (word.length() >= 5 && String.join("", area).contains(word))) {
                score += 2;
            } else {
                // "citragarden 3" and "citra garden 3" are the same place
                return joined(wanted) ? 5 * wanted.size() : NO_MATCH;
            }
        }
        if (inName == 0) {
            return NO_MATCH;
        }
        long needed = name.stream().filter(w -> !OPTIONAL.contains(w)).count();
        return Math.max(0, score - 2 * (int) Math.max(0, needed - inName));
    }

    private boolean joined(List<String> wanted) {
        String typed = String.join("", wanted), full = String.join("", name);
        int at = typed.length() < 5 ? -1 : full.indexOf(typed);
        int end = at + typed.length();
        return at >= 0
                && (end == full.length()
                        || !Character.isDigit(full.charAt(end))
                        || !Character.isDigit(full.charAt(end - 1)));
    }

    /** A number has to be the same: 3 is not the start of 31. */
    private static boolean startsOne(List<String> words, String start) {
        return Character.isDigit(start.charAt(0))
                ? words.contains(start)
                : words.stream().anyMatch(w -> w.startsWith(start));
    }

    private static List<String> words(String text) {
        List<String> found = new ArrayList<>();
        var matcher = WORD.matcher(text == null ? "" : text.toLowerCase(Locale.ROOT));
        while (matcher.find()) {
            String word = matcher.group().intern();
            found.add(found.isEmpty() ? word : ROMAN.getOrDefault(word, word));
        }
        return List.copyOf(found);
    }
}
