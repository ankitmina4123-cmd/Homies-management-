package utils

import (
	"encoding/json"
	"fmt"
	"html"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Premium emojis saved by the management bot (/setemoji and /e <command>).
// The management bot writes them to premium_emoji.json next to its database.
type premiumData struct {
	Map      map[string]string    `json:"map"`
	Commands map[string][]string `json:"commands"`
}

var premium struct {
	sync.Mutex
	mod  time.Time
	data premiumData
	re   *regexp.Regexp
}

var htmlTagRe = regexp.MustCompile(`<[^>]*>`)

func premiumFile() string {
	dir := "/home/app/data"
	if db := os.Getenv("DB_FILE"); db != "" {
		dir = filepath.Dir(db)
	}
	return filepath.Join(dir, "premium_emoji.json")
}

// loadPremium re-reads the file only when it has changed.
func loadPremium() (premiumData, *regexp.Regexp) {
	premium.Lock()
	defer premium.Unlock()

	info, err := os.Stat(premiumFile())
	if err != nil || info.ModTime().Equal(premium.mod) {
		return premium.data, premium.re
	}
	raw, err := os.ReadFile(premiumFile())
	if err != nil {
		return premium.data, premium.re
	}
	var data premiumData
	if err := json.Unmarshal(raw, &data); err != nil {
		return premium.data, premium.re
	}

	keys := make([]string, 0, len(data.Map))
	for k := range data.Map {
		keys = append(keys, regexp.QuoteMeta(k))
	}
	// Longest first, so combined emojis win over their parts.
	sort.Slice(keys, func(i, j int) bool { return len(keys[i]) > len(keys[j]) })

	premium.re = nil
	if len(keys) > 0 {
		premium.re = regexp.MustCompile("(?:" + strings.Join(keys, "|") + ")\\x{FE0F}?")
	}
	premium.data, premium.mod = data, info.ModTime()
	return premium.data, premium.re
}

func emojiTag(id, emoji string) string {
	if _, err := strconv.ParseUint(id, 10, 64); err != nil {
		return emoji
	}
	return fmt.Sprintf(`<tg-emoji emoji-id="%s">%s</tg-emoji>`, id, emoji)
}

// PremiumEmoji swaps normal emojis in an HTML message for the saved premium ones.
// Text inside code, pre, links and existing custom emojis is left alone.
func PremiumEmoji(s string) string {
	data, re := loadPremium()
	if re == nil {
		return s
	}
	replace := func(run string) string {
		return re.ReplaceAllStringFunc(run, func(e string) string {
			id := data.Map[strings.ReplaceAll(e, "\ufe0f", "")]
			if id == "" {
				return e
			}
			return emojiTag(id, e)
		})
	}

	var b strings.Builder
	skip, last := 0, 0
	for _, loc := range htmlTagRe.FindAllStringIndex(s, -1) {
		if skip > 0 {
			b.WriteString(s[last:loc[0]])
		} else {
			b.WriteString(replace(s[last:loc[0]]))
		}
		tag := strings.ToLower(s[loc[0]:loc[1]])
		for _, name := range []string{"code", "pre", "a", "tg-emoji"} {
			if tag == "<"+name+">" || strings.HasPrefix(tag, "<"+name+" ") {
				skip++
			} else if tag == "</"+name+">" && skip > 0 {
				skip--
			}
		}
		b.WriteString(s[loc[0]:loc[1]])
		last = loc[1]
	}
	if skip > 0 {
		b.WriteString(s[last:])
	} else {
		b.WriteString(replace(s[last:]))
	}
	return b.String()
}

// CommandEmoji returns the emoji saved for a command with /e, as HTML.
func CommandEmoji(command string) (string, bool) {
	data, _ := loadPremium()
	v := data.Commands[command]
	if len(v) != 2 {
		return "", false
	}
	return emojiTag(v[0], html.EscapeString(v[1])), true
}
