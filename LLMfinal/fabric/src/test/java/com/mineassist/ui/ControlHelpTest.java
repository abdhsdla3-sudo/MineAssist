package com.mineassist.ui;

import net.minecraft.network.chat.Component;
import net.minecraft.network.chat.contents.KeybindContents;
import net.minecraft.network.chat.contents.TranslatableContents;

public final class ControlHelpTest {
    public static void main(String[] args) {
        for (String question : new String[] {"조작키 알려줘", "Q키는 뭐야?", "F키로 인벤토리 여는거야?", "인벤토리 어떻게 열어?", "달리기 어떻게 해?"}) {
            if (!ControlHelp.matches(question)) throw new AssertionError(question);
        }
        for (String question : new String[] {"쿠키가 필요해", "이 버튼이 왜 작동 안해?", "횃불 어떻게 만들어?"}) {
            if (ControlHelp.matches(question)) throw new AssertionError(question);
        }
        var items = (TranslatableContents) ControlHelp.lines().get(4).getContents();
        String[] expected = {"key.inventory", "key.drop", "key.swapOffhand"};
        for (int i = 0; i < expected.length; i++) {
            var key = (KeybindContents) ((Component) items.getArgs()[i]).getContents();
            if (!expected[i].equals(key.getName())) throw new AssertionError("Actual client key binding must be used");
        }
    }
}
