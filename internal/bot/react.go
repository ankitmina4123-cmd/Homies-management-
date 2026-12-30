package bot

import (
	"os"
	"strconv"
	"strings"
	"time"

	"musicbot/internal/utils"

	td "github.com/AshokShau/gotdbot"
)

// reactToCommand is a placeholder: auto-reactions are switched off until the exact
// reaction API of the Telegram library is confirmed, so the build can never break here.
func reactToCommand(c *td.Client, m *td.Message) {}

// onCmd registers a command handler (and calls reactToCommand for the command message).
func onCmd(c *td.Client, name string, handler func(*td.Client, *td.Message) error) {
	c.OnCommand(name, func(cl *td.Client, m *td.Message) error {
		go reactToCommand(cl, m)
		err := handler(cl, m)
		sendCommandEmoji(cl, m, name)
		return err
	})
}

// sendCommandEmoji sends the premium emoji saved for this command (/e <command>).
// name may be the silent form (splay), which shares the emoji of play.
func sendCommandEmoji(c *td.Client, m *td.Message, name string) {
	name = strings.ToLower(name)
	tag, ok := utils.CommandEmoji(name)
	if !ok && strings.HasPrefix(name, "s") {
		tag, ok = utils.CommandEmoji(name[1:])
	}
	if !ok {
		return
	}
	sent, err := c.SendMessage(m.ChatId, tag, &td.SendMessageOpts{ParseMode: "HTML"})
	if err != nil || sent == nil {
		return
	}
	seconds, err := strconv.Atoi(strings.TrimSpace(os.Getenv("CMD_EMOJI_DELETE_SECONDS")))
	if err != nil || seconds <= 0 {
		return
	}
	time.AfterFunc(time.Duration(seconds)*time.Second, func() {
		_ = c.DeleteMessages(sent.ChatId, []int64{sent.Id}, &td.DeleteMessagesOpts{Revoke: true})
	})
}
