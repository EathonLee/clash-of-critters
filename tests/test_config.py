from fish import config


def test_tuning_parameters_unchanged():
    """守住原本調好的數值；要改請連這裡一起改。"""
    assert config.BUTTON == (215, 670)
    assert config.BUTTON_COLOR_SAMPLE == (170, 650)
    assert config.BITE_BOX == (130, 505)
    assert config.TOP_SKY == (30, 100)
    assert config.CLAIM_SAMPLE == (300, 728)
    assert config.CLAIM_TAP == (217, 728)
    assert config.REWARD_DISMISS == (215, 690)
    assert (config.QTE_BAR_Y, config.QTE_BAR_LEFT, config.QTE_BAR_RIGHT) == (552, 110, 335)
    assert config.LOOP_SLEEP == 0.01
    assert config.SHOW_COLORS is False
    assert config.LEAD_SECONDS == 0.06
    assert config.MAX_LEAD_PIXELS == 15
    assert config.MIN_BAND_WIDTH == 12
    assert config.COVERED_TOLERANCE == 15
    assert config.START_DELAY == 5
    assert config.SETTLEMENT_SLEEP == 1.5
    assert config.REEL_SLEEP == 1.0
    assert config.CAST_SLEEP == 2.0
    assert config.AFTER_HIT_SLEEP == 0.25
    assert config.YELLOW_MEMORY_SECONDS == 0.5
    assert config.MAX_SPEED_SAMPLE_GAP == 0.2
